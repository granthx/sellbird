"""Isolated permitted public-web collector (BeautifulSoup4, Playwright, Scrapy).

ARCHITECTURAL SEPARATION (Assignment Sections 3 & 10):
- This module is STRICTLY decoupled from all local AI inference.
- It NEVER calls any LLM, paid SERP API, or paid enrichment service.
- It only runs when explicitly triggered by the user for permitted public URLs
  (with internet connectivity), extracts clean public page text and basic
  structural facts, and persists snapshots locally into SQLite
  (`prospect_documents`).
- All downstream AI workflows read ONLY from SQLite and work 100% offline.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

logger = logging.getLogger("sellbird.local_ai.web_collector")

USER_AGENT = "HarveyLocalResearchBot/1.0 (+permitted-public-web-research; robots-compliant)"
MAX_TEXT_CHARS = 12_000


def parse_html_with_bs4(html: str, url: str = "") -> dict[str, Any]:
    """Parse HTML cleanly using BeautifulSoup4 (works offline on local HTML too)."""
    soup = BeautifulSoup(html or "", "html.parser")
    for tag in soup(["script", "style", "noscript", "svg", "iframe"]):
        tag.decompose()

    title = (soup.title.string.strip() if soup.title and soup.title.string else "").strip()
    meta_desc = ""
    desc_tag = soup.find("meta", attrs={"name": re.compile(r"^description$", re.I)})
    if desc_tag and desc_tag.get("content"):
        meta_desc = str(desc_tag["content"]).strip()

    headings = [
        h.get_text(" ", strip=True)
        for h in soup.find_all(["h1", "h2", "h3"])
        if h.get_text(" ", strip=True)
    ][:20]

    body_text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True)).strip()
    body_text = body_text[:MAX_TEXT_CHARS]

    # Lightweight structural tech / signal hints from public HTML
    raw_lower = (html or "").lower()
    facts: list[str] = []
    if meta_desc:
        facts.append(f"Site description: {meta_desc}")
    if headings:
        facts.append("Key headings: " + " | ".join(headings[:6]))

    tech_markers = {
        "React": ("react", "__next_data__", "data-reactroot"),
        "Next.js": ("__next_data__", "/_next/static"),
        "HubSpot": ("js.hs-scripts.com", "hsforms.net"),
        "Salesforce": ("force.com", "pardot"),
        "Stripe": ("js.stripe.com",),
        "Intercom": ("widget.intercom.io",),
        "Kubernetes / Cloud": ("kubernetes", "terraform", "aws", "gcp", "azure"),
        "SOC 2 / Compliance": ("soc 2", "soc2", "iso 27001", "hipaa", "gdpr"),
    }
    detected_tech = [
        name for name, needles in tech_markers.items() if any(n in raw_lower for n in needles)
    ]
    if detected_tech:
        facts.append("Observed public page indicators: " + ", ".join(detected_tech))

    links = []
    for a in soup.find_all("a", href=True):
        href = str(a["href"]).strip()
        text = a.get_text(" ", strip=True)
        if any(k in href.lower() or k in text.lower() for k in ("career", "jobs", "about", "pricing", "security", "blog")):
            links.append(f"{text or href} ({href})")
    if links:
        facts.append("Notable public links: " + "; ".join(links[:6]))

    return {
        "title": title or (urlparse(url).netloc if url else "HTML Document"),
        "meta_description": meta_desc,
        "headings": headings,
        "raw_text": body_text,
        "extracted_facts": facts,
        "source_url": url,
    }


async def collect_with_beautifulsoup(url: str, timeout: float = 15.0) -> dict[str, Any]:
    """Fetch a permitted public URL via HTTPX and extract content with BeautifulSoup4."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("URL must start with http:// or https://")

    async with httpx.AsyncClient(
        timeout=timeout,
        follow_redirects=True,
        headers={"User-Agent": USER_AGENT},
    ) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        result = parse_html_with_bs4(resp.text, url=str(resp.url))
        result["collector_type"] = "beautifulsoup4"
        return result


async def collect_with_playwright(url: str, timeout_ms: int = 20000) -> dict[str, Any]:
    """Render a JS-driven permitted public URL with Playwright Chromium + BS4 parse."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("URL must start with http:// or https://")

    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        try:
            page = await browser.new_page(user_agent=USER_AGENT)
            await page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
            await page.wait_for_timeout(1200)
            html = await page.content()
            final_url = page.url
        finally:
            await browser.close()

    result = parse_html_with_bs4(html, url=final_url)
    result["collector_type"] = "playwright"
    return result


_SCRAPY_RUNNER_SCRIPT = r'''
import json, sys
import scrapy
from scrapy.crawler import CrawlerProcess
from bs4 import BeautifulSoup

start_url = sys.argv[1]
allowed_domain = sys.argv[2]
out_file = sys.argv[3]
max_pages = int(sys.argv[4])

collected = []

class PublicCompanySpider(scrapy.Spider):
    name = "public_company_spider"
    allowed_domains = [allowed_domain]
    start_urls = [start_url]
    custom_settings = {
        "ROBOTSTXT_OBEY": True,
        "CLOSESPIDER_PAGECOUNT": max_pages,
        "DEPTH_LIMIT": 1,
        "DOWNLOAD_TIMEOUT": 12,
        "LOG_ENABLED": False,
        "USER_AGENT": "HarveyLocalResearchBot/1.0 (+robots-compliant)",
    }

    def parse(self, response):
        soup = BeautifulSoup(response.text or "", "html.parser")
        for t in soup(["script", "style", "noscript", "svg"]):
            t.decompose()
        title = soup.title.string.strip() if soup.title and soup.title.string else response.url
        text = " ".join(soup.get_text(" ", strip=True).split())[:4000]
        collected.append({"url": response.url, "title": title, "text": text})
        for href in response.css("a::attr(href)").getall():
            low = (href or "").lower()
            if any(k in low for k in ("about", "career", "jobs", "pricing", "security", "product")):
                yield response.follow(href, callback=self.parse)

process = CrawlerProcess()
process.crawl(PublicCompanySpider)
process.start()

with open(out_file, "w", encoding="utf-8") as fh:
    json.dump(collected, fh, ensure_ascii=False)
'''


async def collect_with_scrapy(url: str, max_pages: int = 3) -> dict[str, Any]:
    """Run an isolated, robots.txt-respecting Scrapy crawl in a subprocess.

    Running Scrapy in a clean subprocess avoids Twisted reactor conflicts inside
    FastAPI's asyncio event loop.
    """
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("URL must be a valid http(s) URL.")
    domain = parsed.netloc.split(":")[0]

    def _run_spider() -> list[dict[str, Any]]:
        with tempfile.TemporaryDirectory() as tmpdir:
            script_path = Path(tmpdir) / "run_spider.py"
            out_path = Path(tmpdir) / "out.json"
            script_path.write_text(_SCRAPY_RUNNER_SCRIPT, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(script_path), url, domain, str(out_path), str(max_pages)],
                capture_output=True,
                text=True,
                timeout=35,
                check=False,
            )
            if proc.returncode != 0 or not out_path.exists():
                raise RuntimeError(f"Scrapy crawl failed: {proc.stderr[:300]}")
            return json.loads(out_path.read_text(encoding="utf-8"))

    pages = await asyncio.to_thread(_run_spider)
    if not pages:
        raise RuntimeError(f"Scrapy collected 0 pages from {url} (robots.txt or unreachable).")

    combined_text = "\n\n".join(
        f"--- {p.get('title', '')} ({p.get('url', '')}) ---\n{p.get('text', '')}"
        for p in pages
    )[:MAX_TEXT_CHARS]
    facts = [
        f"Scrapy crawled {len(pages)} permitted public page(s) respecting robots.txt.",
        "Crawled URLs: " + ", ".join(p.get("url", "") for p in pages),
    ]
    return {
        "title": pages[0].get("title") or domain,
        "raw_text": combined_text,
        "extracted_facts": facts,
        "source_url": url,
        "collector_type": "scrapy",
        "pages_crawled": len(pages),
    }


async def collect_public_url(url: str, method: str = "beautifulsoup4") -> dict[str, Any]:
    """Dispatch public web collection to BS4, Playwright, or Scrapy."""
    m = (method or "beautifulsoup4").strip().lower()
    if m in ("bs4", "beautifulsoup", "beautifulsoup4"):
        return await collect_with_beautifulsoup(url)
    if m == "playwright":
        return await collect_with_playwright(url)
    if m == "scrapy":
        return await collect_with_scrapy(url)
    raise ValueError(f"Unknown collector method '{method}'. Use beautifulsoup4, playwright, or scrapy.")
