import re
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

from .config import Settings


class BrowserFetcher:
    def __init__(self, settings: Settings):
        self.settings = settings

    async def fetch_text(self, url: str) -> str:
        try:
            return await self._fetch_with_firefox(url)
        except Exception:
            return await self._fetch_with_httpx(url)

    async def _fetch_with_firefox(self, url: str) -> str:
        async with async_playwright() as p:
            browser = await p.firefox.launch(headless=True)
            page = await browser.new_page(
                user_agent=(
                    "Mozilla/5.0 (X11; Linux x86_64; rv:121.0) "
                    "Gecko/20100101 Firefox/121.0"
                )
            )
            await page.goto(url, wait_until="domcontentloaded", timeout=self.settings.request_timeout_seconds * 1000)
            await page.wait_for_timeout(500)
            html = await page.content()
            await browser.close()
        return clean_html(html)

    async def _fetch_with_httpx(self, url: str) -> str:
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (X11; Linux x86_64; rv:121.0) "
                "Gecko/20100101 Firefox/121.0"
            )
        }
        async with httpx.AsyncClient(timeout=self.settings.request_timeout_seconds, follow_redirects=True) as client:
            response = await client.get(url, headers=headers)
            response.raise_for_status()
        return clean_html(response.text)


def clean_html(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")

    for tag in soup(["script", "style", "noscript", "svg", "canvas", "form", "nav", "footer", "header"]):
        tag.decompose()

    text = soup.get_text("\n")
    lines = []
    seen = set()
    for line in text.splitlines():
        compact = re.sub(r"\s+", " ", line).strip()
        if len(compact) < 40:
            continue
        key = compact.lower()
        if key in seen:
            continue
        seen.add(key)
        lines.append(compact)

    return "\n".join(lines)


def domain_of(url: str) -> str:
    return urlparse(url).netloc.replace("www.", "").lower()
