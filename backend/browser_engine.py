import base64
from urllib.parse import urlparse, parse_qs, unquote
from playwright.async_api import async_playwright, Page, Browser, Playwright

BLOCK_SIGNATURES = (
    "additional verification required",
    "checking your browser",
    "just a moment",
    "verify you are human",
    "cloudflare",
    "ray id",
    "access denied",
    "enable javascript and cookies",
    "captcha",
    "pardon our interruption",
)

def is_blocked_page(text: str) -> bool:
    low = (text or "").lower()
    if len(low.strip()) < 180:
        return True
    return any(sig in low for sig in BLOCK_SIGNATURES)

TAG_ELEMENTS_JS = """
() => {
  document.querySelectorAll('[data-bp-id]').forEach(el => el.removeAttribute('data-bp-id'));
  const nodes = document.querySelectorAll('a[href], button, input, select');
  const results = [];
  let idx = 0;
  for (const el of nodes) {
    const rect = el.getBoundingClientRect();
    if (rect.width === 0 || rect.height === 0) continue;
    el.setAttribute('data-bp-id', String(idx));
    const tag = el.tagName.toLowerCase();
    const label = (
      el.innerText || el.getAttribute('placeholder') || el.getAttribute('aria-label') || ''
    ).replace(/\\s+/g, ' ').trim().slice(0, 50);
    if (label && (label.toLowerCase().includes('contact') || label.toLowerCase().includes('about') || tag === 'input')) {
      results.push(`[${idx}] ${tag.toUpperCase()} "${label}"`);
      idx++;
    }
    if (idx >= 20) break;
  }
  return results.join('\\n');
}
"""

class BrowserEngine:
    def __init__(self, headless: bool = True):
        self.headless = headless
        self.pw: Playwright | None = None
        self.browser: Browser | None = None
        self.page: Page | None = None

    async def start(self):
        self.pw = await async_playwright().start()
        self.browser = await self.pw.chromium.launch(
            headless=self.headless,
            args=[
                "--disable-gpu",
                "--disable-extensions",
                "--no-sandbox",
                "--disable-blink-features=AutomationControlled",
                "--js-flags=--max-old-space-size=512",
            ],
        )
        ctx = await self.browser.new_context(
            viewport={"width": 960, "height": 540},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",
        )
        self.page = await ctx.new_page()
        await self.page.route(
            "**/*",
            lambda r: r.abort()
            if r.request.resource_type in ("media", "font")
            else r.continue_(),
        )

    async def stop(self):
        if self.browser:
            await self.browser.close()
        if self.pw:
            await self.pw.stop()

    async def goto(self, url: str):
        await self.page.goto(url, wait_until="domcontentloaded", timeout=9000)
        await self.page.wait_for_timeout(800)

    async def observe(self) -> tuple[str, str, str]:
        url = self.page.url
        text = await self.page.inner_text("body")
        elements = await self.page.evaluate(TAG_ELEMENTS_JS)
        return url, text[:3500], elements[:1200]

    async def screenshot_b64(self) -> str | None:
        try:
            raw = await self.page.screenshot(type="jpeg", quality=45)
            return base64.b64encode(raw).decode("ascii")
        except Exception:
            return None

    async def click(self, element_id: int):
        loc = self.page.locator(f'[data-bp-id="{element_id}"]').first
        await loc.click(timeout=4000)
        await self.page.wait_for_timeout(900)

    async def fill(self, element_id: int, value: str):
        loc = self.page.locator(f'[data-bp-id="{element_id}"]').first
        await loc.fill(value, timeout=4000)
        await loc.press("Enter")
        await self.page.wait_for_timeout(1000)