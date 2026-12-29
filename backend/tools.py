import re
from urllib.parse import urlparse
from firecrawl import AsyncFirecrawl
from config import FIRECRAWL_API_KEY
from browser_engine import BrowserEngine

def _get(obj, key, default=None):
    return obj.get(key, default) if isinstance(obj, dict) else getattr(obj, key, default)

class AgentToolbox:
    """Explicit toolset used by BrowserPilot's agents."""

    def __init__(self, browser: BrowserEngine):
        self.browser = browser
        self.firecrawl = AsyncFirecrawl(api_key=FIRECRAWL_API_KEY) if FIRECRAWL_API_KEY else AsyncFirecrawl()

    async def tool_web_search(self, query: str, limit: int = 8) -> list[str]:
        results = await self.firecrawl.search(query, limit=limit)
        web_items = _get(results, "web") or []
        blocked = ("facebook.com", "twitter.com", "x.com", "linkedin.com", "youtube.com", "instagram.com", "wikipedia.org")
        urls = []
        for item in web_items:
            link = _get(item, "url", "")
            domain = urlparse(link).netloc.lower()
            if link.startswith("http") and domain and not any(b in domain for b in blocked):
                urls.append(link)
        return urls

    async def tool_open_page(self, url: str) -> tuple[str, str, str]:
        await self.browser.goto(url)
        return await self.browser.observe()

    async def tool_scroll_page(self) -> tuple[str, str, str]:
        await self.browser.page.evaluate("window.scrollBy(0, document.body.scrollHeight * 0.6)")
        await self.browser.page.wait_for_timeout(800)
        return await self.browser.observe()

    async def tool_click_element(self, element_id: int) -> tuple[str, str, str]:
        await self.browser.click(element_id)
        return await self.browser.observe()

    async def tool_fill_form(self, element_id: int, value: str) -> tuple[str, str, str]:
        await self.browser.fill(element_id, value)
        return await self.browser.observe()

    async def tool_scan_contacts(self) -> dict:
        """Deterministic DOM + Regex contact harvester."""
        page = self.browser.page
        html_text = await page.inner_text("body")
        hrefs = await page.eval_on_selector_all("a[href]", "els => els.map(e => e.getAttribute('href') || '')")

        emails = set(re.findall(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", html_text))
        phones = set(re.findall(r"(?:\+91[\s-]?)?[6-9]\d{9}|\+91[\s-]?\d{2,4}[\s-]?\d{6,8}", html_text))

        for h in hrefs:
            if h.startswith("mailto:"):
                emails.add(h.replace("mailto:", "").split("?")[0].strip())
            elif h.startswith("tel:"):
                phones.add(h.replace("tel:", "").strip())

        clean_emails = [e for e in emails if not any(bad in e.lower() for bad in ("example.com", "wixpress", "sentry.io", ".png", ".jpg"))]
        return {
            "emails": list(clean_emails)[:3],
            "phones": list(phones)[:3],
        }

    async def tool_scrape_fallback(self, url: str) -> str:
        doc = await self.firecrawl.scrape(url, formats=["markdown"])
        return (_get(doc, "markdown") or "")[:4000]