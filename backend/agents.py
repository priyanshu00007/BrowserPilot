import json
import re
from urllib.parse import urlparse

import config
from qwen_client import ask_qwen
from schemas import SearchPlan, BrowserAction, CompanyInfo, ExtractionBatch, ExecutiveReport
from browser_engine import BrowserEngine, is_blocked_page
from tools import AgentToolbox
from tool_registry import match_portal_urls
from db import save_mission, get_playbook
from integrations import send_to_webhook

FALSE_POSITIVE_NAMES = {
    "chatgpt", "claude", "gemini", "perplexity", "openai", "anthropic",
    "google", "microsoft", "facebook", "linkedin", "twitter", "instagram", "youtube",
    "clutch", "goodfirms", "naukri", "indeed", "glassdoor", "internshala", "wellfound",
    "company a", "company b", "company c", "company x", "company y", "unknown", "n/a", "none", "example"
}

# 1. RESEARCH AGENT (Uses 108-Tool Portal Knowledge Base + Firecrawl Search)
async def research_agent(goal: str, tools: AgentToolbox, seen_domains: set[str]):
    portal_urls, portal_names = match_portal_urls(goal)
    if portal_names:
        yield "log", f"[Knowledge Base] Matched portals: {', '.join(portal_names[:5])}"

    plan: SearchPlan = await ask_qwen(
        system_prompt="Generate 2 short web search queries to find official websites, job boards, or directories matching the goal.",
        user_prompt=f"Goal: {goal}",
        schema=SearchPlan,
        max_tokens=120,
    )
    yield "log", f"[Research] Queries: {plan.queries}"

    found_urls = list(portal_urls)
    for u in found_urls:
        seen_domains.add(urlparse(u).netloc.lower())

    for query in plan.queries[:2]:
        try:
            yield "log", f"[Tool: web_search] '{query}'"
            urls = await tools.tool_web_search(query, limit=6)
            added = 0
            for link in urls:
                domain = urlparse(link).netloc.lower()
                if domain not in seen_domains:
                    seen_domains.add(domain)
                    found_urls.append(link)
                    added += 1
            yield "log", f"[Research] Found {added} new URLs"
        except Exception as e:
            yield "log", f"[Research] Search error: {e}"

    yield "done_research", found_urls

# 2 & 3. NAVIGATION + ANTI-BOT CLOUDFLARE BYPASS + CONTACT SCANNING
async def navigate_and_interact_agent(goal: str, url: str, tools: AgentToolbox):
    combined_text = ""
    contacts = {"emails": [], "phones": []}
    blocked = False

    try:
        cur_url, text, elements = await tools.tool_open_page(url)
        shot = await tools.browser.screenshot_b64()
        if shot:
            yield "screenshot", shot

        if is_blocked_page(text):
            blocked = True
            yield "navigate", "[Anti-Bot] Cloudflare/Verification detected on Playwright -> switching to Firecrawl..."
        else:
            combined_text = text
            contacts = await tools.tool_scan_contacts()
            if contacts["emails"] or contacts["phones"]:
                yield "navigate", f"[Tool: scan_contacts] Found {len(contacts['emails'])} email(s), {len(contacts['phones'])} phone(s)"

            if not contacts["emails"] and elements.strip():
                decision: BrowserAction = await ask_qwen(
                    system_prompt=(
                        "Inspect elements [id]. Pick 'click' if a Contact/About link exists to find email/phone. "
                        "Pick 'fill' ONLY for a search/filter box. Pick 'scroll' if list is cut off. Otherwise 'extract'."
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
                elif decision.action == "scroll":
                    yield "navigate", "[Tool: scroll_page] Loading more items..."
                    try:
                        _, sub_text, _ = await tools.tool_scroll_page()
                        combined_text = sub_text[:3200]
                    except Exception:
                        pass
    except Exception:
        blocked = True

    if blocked or len(combined_text.strip()) < 200:
        yield "navigate", "[Tool: firecrawl_scrape] Fetching clean Markdown bypass..."
        try:
            combined_text = await tools.tool_scrape_fallback(url)
        except Exception as e:
            yield "navigate", f"[Tool: firecrawl_scrape] Failed: {e}"

    yield "done_nav", {"text": combined_text, "contacts": contacts}

# 4. DATA EXTRACTION AGENT
async def extraction_agent(goal: str, url: str, page_text: str, scanned_contacts: dict) -> list[CompanyInfo]:
    if len(page_text.strip()) < 100 or is_blocked_page(page_text):
        return []

    batch: ExtractionBatch = await ask_qwen(
        system_prompt=(
            "Extract real companies matching the goal from this text. "
            "NEVER invent fake placeholders like 'Company A', 'Company B', or extract tools like ChatGPT/Claude/Gemini. "
            "If this is a job portal or directory (Naukri, Glassdoor, Clutch, Wellfound), set is_directory_page=true and extract up to 5 real company names."
        ),
        user_prompt=(
            f"Goal: {goal}\nSource URL: {url}\n"
            f"Detected Emails: {scanned_contacts.get('emails')}\n"
            f"Detected Phones: {scanned_contacts.get('phones')}\n\n"
            f"Text:\n{page_text[:3200]}"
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

# 4B. B2B CONTACT ENRICHMENT TOOL (Resolves official site + /contact email/phone for leads from Job Portals/Maps!)
async def enrich_company_contacts(record: dict, tools: AgentToolbox) -> dict:
    if record.get("email") and record.get("website") and "glassdoor" not in record["website"] and "naukri" not in record["website"]:
        return record
    try:
        urls = await tools.tool_web_search(f"{record['name']} official website contact", limit=2)
        if urls:
            official = urls[0]
            record["website"] = official
            _, text, _ = await tools.tool_open_page(official)
            if not is_blocked_page(text):
                c = await tools.tool_scan_contacts()
                if not record.get("email") and c["emails"]:
                    record["email"] = c["emails"][0]
                if not record.get("phone") and c["phones"]:
                    record["phone"] = c["phones"][0]
    except Exception:
        pass
    return record

# 5. VERIFICATION AGENT
def verification_agent(company: CompanyInfo, fallback_url: str, existing_names: set[str]) -> tuple[bool, dict, str]:
    name = company.name.strip()
    low = name.lower()
    if not name or len(name) < 2 or low in existing_names:
        return False, {}, "Duplicate or empty name"
    if low in FALSE_POSITIVE_NAMES or any(fp in low for fp in ("chatgpt", "claude", "gemini", "perplexity", "company a", "company b", "company c")):
        return False, {}, f"Filtered placeholder/non-target ({name})"

    data = company.model_dump()
    if not data.get("website") or not str(data["website"]).startswith("http"):
        data["website"] = fallback_url
    if data.get("email") and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", data["email"]):
        data["email"] = None

    data["verified"] = True
    return True, data, "Verified"

# 6. SUPERVISOR AGENT
async def run_supervisor_mission(
    goal: str,
    target_count: int,
    playbook_id: int | None = None,
    webhook_url: str | None = None,
):
    config.reload_config()
    browser = BrowserEngine(headless=config.HEADLESS)
    await browser.start()
    tools = AgentToolbox(browser)

    companies: list[dict] = []
    seen_domains: set[str] = set()
    existing_names: set[str] = set()
    visited_urls: list[str] = []
    queue: list[str] = []

    active_model = config.CLOUD_MODEL if config.AI_PROVIDER == "cloud" else config.OLLAMA_MODEL

    try:
        if playbook_id:
            pb = get_playbook(playbook_id)
            if pb:
                queue = list(pb["urls"])
                yield {"active_agent": "supervisor", "log": f"[Playbook Replay] '{pb['name']}' ({len(queue)} URLs)", "companies": companies}

        if not queue:
            yield {
                "active_agent": "supervisor",
                "log": f"[Supervisor] V3 Ready | {config.AI_PROVIDER.upper()}: {active_model} | {'Headless' if config.HEADLESS else 'Live Window'}",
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

            if len(nav_result["text"].strip()) < 100 or is_blocked_page(nav_result["text"]):
                yield {"active_agent": "navigate", "log": f"[Navigation] Skipped blocked/empty page: {url}", "companies": companies}
                continue

            yield {"active_agent": "extract", "log": "[Extraction] Parsing structured companies...", "companies": companies}
            extracted_list = await extraction_agent(goal, url, nav_result["text"], nav_result["contacts"])

            for item in extracted_list:
                if len(companies) >= target_count:
                    break
                ok, record, reason = verification_agent(item, url, existing_names)
                if ok:
                    if not record.get("email"):
                        yield {"active_agent": "verify", "log": f"[Tool: enrich_contacts] Finding official website & email for {record['name']}...", "companies": companies}
                        record = await enrich_company_contacts(record, tools)
                    existing_names.add(record["name"].lower())
                    companies.append(record)
                    yield {
                        "active_agent": "verify",
                        "log": f"[Verification] Approved #{len(companies)}: {record['name']} ({record['category']})",
                        "companies": companies,
                    }
                else:
                    yield {"active_agent": "verify", "log": f"[Verification] Rejected: {reason}", "companies": companies}

        yield {"active_agent": "supervisor", "log": "[Supervisor] Writing Executive Report...", "companies": companies}
        structured_report: ExecutiveReport = await ask_qwen(
            system_prompt=(
                "Write a structured Executive Report. ONLY cite exact company names present in the Verified Companies JSON. "
                "NEVER invent 'Company A' or 'Company B'."
            ),
            user_prompt=f"Goal: {goal}\n\nVerified Companies ({len(companies)}):\n{json.dumps(companies, indent=2)}",
            schema=ExecutiveReport,
            max_tokens=700,
        )
        report_dict = structured_report.model_dump()

        mission_id = save_mission(goal, target_count, companies, report_dict, visited_urls)
        yield {"active_agent": "supervisor", "log": f"[Database] Saved Mission #{mission_id}", "companies": companies}

        if webhook_url and webhook_url.strip():
            try:
                msg = await send_to_webhook(webhook_url.strip(), goal, companies, report_dict)
                yield {"active_agent": "supervisor", "log": f"[Webhook] {msg}", "companies": companies}
            except Exception as e:
                yield {"active_agent": "supervisor", "log": f"[Webhook] Error: {e}", "companies": companies}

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