import json
import re
from urllib.parse import urlparse
from firecrawl import AsyncFirecrawl

from config import FIRECRAWL_API_KEY, HEADLESS, OLLAMA_MODEL
from qwen_client import ask_qwen
from schemas import SearchPlan, BrowserAction, CompanyInfo, ExtractionBatch
from browser_engine import BrowserEngine

def _get(obj, key, default=None):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)

def _get_firecrawl() -> AsyncFirecrawl:
    return AsyncFirecrawl(api_key=FIRECRAWL_API_KEY) if FIRECRAWL_API_KEY else AsyncFirecrawl()

# 1. RESEARCH AGENT (Firecrawl Live Web Search)
async def research_agent(goal: str, seen_domains: set[str]):
    plan: SearchPlan = await ask_qwen(
        system_prompt="Generate 2 short web search queries to find official websites or directories matching the goal.",
        user_prompt=f"Goal: {goal}",
        schema=SearchPlan,
        max_tokens=120,
    )
    yield "log", f"[Research] Planned queries: {plan.queries}"

    firecrawl = _get_firecrawl()
    found_urls = []
    blocked_domains = ("facebook.com", "twitter.com", "x.com", "linkedin.com", "youtube.com", "instagram.com", "wikipedia.org")

    for query in plan.queries[:2]:
        try:
            yield "log", f"[Research] Firecrawl searching: '{query}'"
            results = await firecrawl.search(query, limit=6)
            web_items = _get(results, "web") or []

            added = 0
            for item in web_items:
                link = _get(item, "url", "")
                domain = urlparse(link).netloc.lower()
                if (
                    link.startswith("http")
                    and domain
                    and not any(b in domain for b in blocked_domains)
                    and domain not in seen_domains
                ):
                    seen_domains.add(domain)
                    found_urls.append(link)
                    added += 1

            yield "log", f"[Research] Firecrawl returned {added} clean URLs"
        except Exception as e:
            yield "log", f"[Research] Firecrawl error: {e}"

    yield "done_research", found_urls

# 2 & 3. NAVIGATION + FORM-FILLING (Playwright + Firecrawl Scrape Fallback)
async def navigate_and_interact_agent(goal: str, url: str, browser: BrowserEngine):
    combined_text = ""
    try:
        await browser.goto(url)
        cur_url, text, elements = await browser.observe()
        combined_text = text

        if len(text.strip()) > 200 and "@" not in text and elements.strip():
            decision: BrowserAction = await ask_qwen(
                system_prompt=(
                    "Look at elements [id]. Pick 'click' if there is a Contact/About link, "
                    "'fill' only for a search/filter box, or 'extract' otherwise."
                ),
                user_prompt=f"URL: {cur_url}\nElements:\n{elements}",
                schema=BrowserAction,
                max_tokens=100,
            )
            if decision.action == "click" and decision.element_id is not None:
                yield "navigate", f"[Navigation] Clicking [{decision.element_id}] ({decision.reason})"
                try:
                    await browser.click(decision.element_id)
                    _, sub_text, _ = await browser.observe()
                    combined_text = text[:1800] + "\n--- CONTACT ---\n" + sub_text[:1800]
                except Exception:
                    pass
            elif decision.action == "fill" and decision.element_id is not None and decision.value:
                yield "form_fill", f"[Form-Fill] Filling [{decision.element_id}] with '{decision.value}'"
                try:
                    await browser.fill(decision.element_id, decision.value)
                    _, sub_text, _ = await browser.observe()
                    combined_text = sub_text[:3000]
                except Exception:
                    pass
    except Exception:
        combined_text = ""

    if len(combined_text.strip()) < 200:
        yield "navigate", "[Navigation] Falling back to Firecrawl Scrape..."
        try:
            firecrawl = _get_firecrawl()
            doc = await firecrawl.scrape(url, formats=["markdown"])
            combined_text = (_get(doc, "markdown") or "")[:3500]
        except Exception as e:
            yield "navigate", f"[Navigation] Firecrawl scrape failed: {e}"

    yield "done_nav", combined_text

# 4. DATA EXTRACTION AGENT
async def extraction_agent(goal: str, url: str, page_text: str) -> list[CompanyInfo]:
    if len(page_text.strip()) < 100:
        return []
    batch: ExtractionBatch = await ask_qwen(
        system_prompt=(
            "Extract software/IT companies matching the goal from this text. "
            "If this is a directory listing multiple companies, extract up to 5 of them. "
            "If irrelevant (news/blog with no companies), return an empty list."
        ),
        user_prompt=f"Goal: {goal}\nSource URL: {url}\n\nText:\n{page_text[:3200]}",
        schema=ExtractionBatch,
        max_tokens=600,
    )
    return batch.companies

# 5. VERIFICATION AGENT
def verification_agent(company: CompanyInfo, fallback_url: str, existing_names: set[str]) -> tuple[bool, dict, str]:
    name = company.name.strip()
    if not name or len(name) < 2 or name.lower() in existing_names:
        return False, {}, "Duplicate or empty name"

    data = company.model_dump()
    if not data.get("website") or not str(data["website"]).startswith("http"):
        data["website"] = fallback_url

    if data.get("email") and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", data["email"]):
        data["email"] = None

    data["verified"] = True
    return True, data, "Verified"

# 6. SUPERVISOR AGENT
async def run_supervisor_mission(goal: str, target_count: int):
    browser = BrowserEngine(headless=HEADLESS)
    await browser.start()

    companies: list[dict] = []
    seen_domains: set[str] = set()
    existing_names: set[str] = set()
    queue: list[str] = []

    fc_mode = "API Key" if FIRECRAWL_API_KEY else "Keyless Free Tier"
    browser_mode = "Headless" if HEADLESS else "Live Window"

    try:
        yield {
            "active_agent": "supervisor",
            "log": f"[Supervisor] Ready | Model: {OLLAMA_MODEL} | Firecrawl: {fc_mode} | Browser: {browser_mode}",
            "companies": companies,
        }

        async for kind, payload in research_agent(goal, seen_domains):
            if kind == "done_research":
                queue = payload
            else:
                yield {"active_agent": "research", "log": payload, "companies": companies}

        if not queue:
            yield {"active_agent": "supervisor", "log": "[Supervisor] Firecrawl returned 0 URLs. Add FIRECRAWL_API_KEY in .env if rate-limited.", "companies": companies, "done": True}
            return

        visits = 0
        max_visits = target_count * 2

        while queue and len(companies) < target_count and visits < max_visits:
            url = queue.pop(0)
            visits += 1
            yield {"active_agent": "navigate", "log": f"[Navigation] Visiting ({visits}) {url}", "companies": companies}

            page_text = ""
            async for stage, payload in navigate_and_interact_agent(goal, url, browser):
                if stage == "done_nav":
                    page_text = payload
                else:
                    yield {"active_agent": stage, "log": payload, "companies": companies}

            if len(page_text.strip()) < 100:
                yield {"active_agent": "navigate", "log": f"[Navigation] Empty page skipped: {url}", "companies": companies}
                continue

            yield {"active_agent": "extract", "log": "[Extraction] Extracting company data with Qwen...", "companies": companies}
            extracted_list = await extraction_agent(goal, url, page_text)

            if not extracted_list:
                yield {"active_agent": "extract", "log": "[Extraction] No matching companies on page.", "companies": companies}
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

        yield {"active_agent": "supervisor", "log": "[Supervisor] Writing executive Markdown report...", "companies": companies}
        report = await ask_qwen(
            system_prompt="Write a concise Markdown report categorizing these companies with a summary table.",
            user_prompt=f"Goal: {goal}\n\nCompanies:\n{json.dumps(companies, indent=2)}",
            max_tokens=700,
        )

        yield {"active_agent": "supervisor", "log": "[Supervisor] Mission complete!", "companies": companies, "final_report": report, "done": True}

    finally:
        await browser.stop()