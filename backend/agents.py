import json
import re
from urllib.parse import urlparse

from config import FIRECRAWL_API_KEY, HEADLESS, OLLAMA_MODEL
from qwen_client import ask_qwen
from schemas import SearchPlan, BrowserAction, CompanyInfo, ExtractionBatch, ExecutiveReport
from browser_engine import BrowserEngine
from tools import AgentToolbox
from db import save_mission, get_playbook
from integrations import send_to_webhook

FALSE_POSITIVE_NAMES = {
    "chatgpt", "claude", "gemini", "perplexity", "openai", "anthropic",
    "google", "microsoft", "facebook", "linkedin", "twitter", "instagram", "youtube", "clutch", "goodfirms"
}

async def research_agent(goal: str, tools: AgentToolbox, seen_domains: set[str]):
    plan: SearchPlan = await ask_qwen(
        system_prompt="Generate 2 short Google search queries to find official software company websites or directories matching the goal.",
        user_prompt=f"Goal: {goal}",
        schema=SearchPlan,
        max_tokens=120,
    )
    yield "log", f"[Research] Queries: {plan.queries}"

    found_urls = []
    for query in plan.queries[:2]:
        try:
            yield "log", f"[Tool: web_search] '{query}'"
            urls = await tools.tool_web_search(query, limit=8)
            added = 0
            for link in urls:
                domain = urlparse(link).netloc.lower()
                if domain not in seen_domains:
                    seen_domains.add(domain)
                    found_urls.append(link)
                    added += 1
            yield "log", f"[Research] Found {added} new websites"
        except Exception as e:
            yield "log", f"[Research] Search error: {e}"

    yield "done_research", found_urls

async def navigate_and_interact_agent(goal: str, url: str, tools: AgentToolbox):
    combined_text = ""
    contacts = {"emails": [], "phones": []}
    shot = None

    try:
        cur_url, text, elements = await tools.tool_open_page(url)
        combined_text = text
        shot = await tools.browser.screenshot_b64()
        if shot:
            yield "screenshot", shot

        contacts = await tools.tool_scan_contacts()
        if contacts["emails"] or contacts["phones"]:
            yield "navigate", f"[Tool: scan_contacts] Found {len(contacts['emails'])} email(s), {len(contacts['phones'])} phone(s)"

        if not contacts["emails"] and len(text.strip()) > 200 and elements.strip():
            decision: BrowserAction = await ask_qwen(
                system_prompt=(
                    "Inspect elements [id]. Pick 'click' if a Contact/About link exists to find email/phone. "
                    "Pick 'fill' ONLY for a search/filter box. Pick 'scroll' if content looks cut off. Otherwise 'extract'."
                ),
                user_prompt=f"URL: {cur_url}\nElements:\n{elements}",
                schema=BrowserAction,
                max_tokens=100,
            )

            if decision.action == "click" and decision.element_id is not None:
                yield "navigate", f"[Tool: click_element] [{decision.element_id}] ({decision.reason})"
                try:
                    _, sub_text, _ = await tools.tool_click_element(decision.element_id)
                    shot = await tools.browser.screenshot_b64()
                    if shot:
                        yield "screenshot", shot
                    sub_contacts = await tools.tool_scan_contacts()
                    contacts["emails"] = list(dict.fromkeys(contacts["emails"] + sub_contacts["emails"]))
                    contacts["phones"] = list(dict.fromkeys(contacts["phones"] + sub_contacts["phones"]))
                    combined_text = text[:1600] + "\n--- CONTACT PAGE ---\n" + sub_text[:2000]
                except Exception:
                    pass

            elif decision.action == "fill" and decision.element_id is not None and decision.value:
                yield "form_fill", f"[Tool: fill_form] Typing '{decision.value}' in [{decision.element_id}]"
                try:
                    _, sub_text, _ = await tools.tool_fill_form(decision.element_id, decision.value)
                    shot = await tools.browser.screenshot_b64()
                    if shot:
                        yield "screenshot", shot
                    combined_text = sub_text[:3200]
                except Exception:
                    pass

            elif decision.action == "scroll":
                yield "navigate", "[Tool: scroll_page] Scrolling..."
                try:
                    _, sub_text, _ = await tools.tool_scroll_page()
                    shot = await tools.browser.screenshot_b64()
                    if shot:
                        yield "screenshot", shot
                    combined_text = sub_text[:3200]
                except Exception:
                    pass
    except Exception:
        combined_text = ""

    if len(combined_text.strip()) < 200:
        yield "navigate", "[Tool: scrape_fallback] Playwright blocked -> Firecrawl Scrape"
        try:
            combined_text = await tools.tool_scrape_fallback(url)
        except Exception as e:
            yield "navigate", f"[Tool: scrape_fallback] Failed: {e}"

    yield "done_nav", {"text": combined_text, "contacts": contacts}

async def extraction_agent(goal: str, url: str, page_text: str, scanned_contacts: dict) -> list[CompanyInfo]:
    if len(page_text.strip()) < 100:
        return []

    batch: ExtractionBatch = await ask_qwen(
        system_prompt=(
            "Extract the company described by this website matching the goal. "
            "IGNORE third-party AI tools/footer links like ChatGPT, Claude, Gemini, Perplexity, or social links. "
            "Only set is_directory_page=true and extract multiple companies if the page is clearly a list/directory of multiple IT firms."
        ),
        user_prompt=(
            f"Goal: {goal}\nSource URL: {url}\n"
            f"Detected Emails on Page: {scanned_contacts.get('emails')}\n"
            f"Detected Phones on Page: {scanned_contacts.get('phones')}\n\n"
            f"Page Text:\n{page_text[:3000]}"
        ),
        schema=ExtractionBatch,
        max_tokens=600,
    )

    companies = batch.companies if batch.is_directory_page else batch.companies[:1]
    if not batch.is_directory_page and len(companies) == 1:
        if not companies[0].email and scanned_contacts.get("emails"):
            companies[0].email = scanned_contacts["emails"][0]
        if not companies[0].phone and scanned_contacts.get("phones"):
            companies[0].phone = scanned_contacts["phones"][0]

    return companies

def verification_agent(company: CompanyInfo, fallback_url: str, existing_names: set[str]) -> tuple[bool, dict, str]:
    name = company.name.strip()
    low = name.lower()
    if not name or len(name) < 2 or low in existing_names:
        return False, {}, "Duplicate or empty name"
    if any(fp in low for fp in FALSE_POSITIVE_NAMES):
        return False, {}, f"Filtered non-target platform ({name})"

    data = company.model_dump()
    if not data.get("website") or not str(data["website"]).startswith("http"):
        data["website"] = fallback_url
    if data.get("email") and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", data["email"]):
        data["email"] = None

    data["verified"] = True
    return True, data, "Verified"

async def run_supervisor_mission(
    goal: str,
    target_count: int,
    playbook_id: int | None = None,
    webhook_url: str | None = None,
):
    browser = BrowserEngine(headless=HEADLESS)
    await browser.start()
    tools = AgentToolbox(browser)

    companies: list[dict] = []
    seen_domains: set[str] = set()
    existing_names: set[str] = set()
    visited_urls: list[str] = []
    queue: list[str] = []

    try:
        # Playbook Replay vs Fresh Research
        if playbook_id:
            pb = get_playbook(playbook_id)
            if pb:
                queue = list(pb["urls"])
                yield {
                    "active_agent": "supervisor",
                    "log": f"[Playbook Replay] Loaded '{pb['name']}' ({len(queue)} saved URLs) — skipping search!",
                    "companies": companies,
                }

        if not queue:
            yield {
                "active_agent": "supervisor",
                "log": f"[Supervisor] Starting Mission | {OLLAMA_MODEL} | {'Headless' if HEADLESS else 'Live Window'}",
                "companies": companies,
            }
            async for kind, payload in research_agent(goal, tools, seen_domains):
                if kind == "done_research":
                    queue = payload
                else:
                    yield {"active_agent": "research", "log": payload, "companies": companies}

        if not queue:
            yield {"active_agent": "supervisor", "log": "[Supervisor] No URLs found.", "companies": companies, "done": True}
            return

        visits = 0
        max_visits = max(target_count * 3, len(queue))

        while queue and len(companies) < target_count and visits < max_visits:
            url = queue.pop(0)
            visits += 1
            visited_urls.append(url)
            yield {"active_agent": "navigate", "log": f"[Navigation] Visiting ({visits}) {url}", "companies": companies}

            nav_result = {"text": "", "contacts": {"emails": [], "phones": []}}
            async for stage, payload in navigate_and_interact_agent(goal, url, tools):
                if stage == "done_nav":
                    nav_result = payload
                elif stage == "screenshot":
                    yield {"screenshot": payload}
                else:
                    yield {"active_agent": stage, "log": payload, "companies": companies}

            if len(nav_result["text"].strip()) < 100:
                yield {"active_agent": "navigate", "log": f"[Navigation] Skipped empty page: {url}", "companies": companies}
                continue

            yield {"active_agent": "extract", "log": "[Extraction] Extracting structured company data...", "companies": companies}
            extracted_list = await extraction_agent(goal, url, nav_result["text"], nav_result["contacts"])

            if not extracted_list:
                yield {"active_agent": "extract", "log": "[Extraction] No matching companies found.", "companies": companies}
                continue

            for item in extracted_list:
                if len(companies) >= target_count:
                    break
                ok, record, reason = verification_agent(item, url, existing_names)
                if ok:
                    existing_names.add(record["name"].lower())
                    companies.append(record)
                    yield {
                        "active_agent": "verify",
                        "log": f"[Verification] Approved #{len(companies)}: {record['name']} ({record['category']})",
                        "companies": companies,
                    }

        yield {"active_agent": "supervisor", "log": "[Supervisor] Building structured Executive Report...", "companies": companies}
        structured_report: ExecutiveReport = await ask_qwen(
            system_prompt="You are an Executive Analyst. Produce a structured report summarizing the verified companies, categories, key findings, and actionable recommendations.",
            user_prompt=f"Goal: {goal}\n\nVerified Companies ({len(companies)}):\n{json.dumps(companies, indent=2)}",
            schema=ExecutiveReport,
            max_tokens=700,
        )
        report_dict = structured_report.model_dump()

        # Save mission persistently to SQLite
        mission_id = save_mission(goal, target_count, companies, report_dict, visited_urls)
        yield {"active_agent": "supervisor", "log": f"[Database] Saved Mission #{mission_id} to SQLite", "companies": companies}

        # Optional Webhook / Google Sheets push
        if webhook_url and webhook_url.strip():
            try:
                msg = await send_to_webhook(webhook_url.strip(), goal, companies, report_dict)
                yield {"active_agent": "supervisor", "log": f"[Webhook] {msg}", "companies": companies}
            except Exception as e:
                yield {"active_agent": "supervisor", "log": f"[Webhook] Failed: {e}", "companies": companies}

        yield {
            "active_agent": "supervisor",
            "log": "[Supervisor] Mission complete!",
            "companies": companies,
            "visited_urls": visited_urls,
            "structured_report": report_dict,
            "done": True,
        }

    finally:
        await browser.stop()