"""Scrape sud.gov.kz/rus/bank court case bank via Playwright.

Live probe (2026-07-10): the search form is a Drupal-style POST at
`/rus/bank` with hidden fields (`form_build_id`, `form_id=_court_cases_bank`)
plus a category dropdown, keywords, dates, region, and result. The site
loads Google reCAPTCHA v2 (`recaptcha/api.js`) sitewide and requires it
for the feedback form. Direct `requests.post` submissions round-trip to
the same page with no result rows — consistent with anti-bot filtering.

Per the project's rules, we do NOT try to bypass the CAPTCHA. Instead
this script:

  1. Opens the search page with Playwright to render JS naturally.
  2. Runs a small sample of category-based searches.
  3. If a CAPTCHA / bot-protection page appears, or the first search
     returns no result rows twice in a row, stops and logs.
  4. Otherwise, collects a handful of case URLs per sampled category and
     saves them under the required schema.
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw" / "sud_gov_kz"
OUT_PATH = ROOT / "data" / "processed" / "court_cases.jsonl"
LOG_PATH = ROOT / "logs" / "sud_gov_kz_scrape.log"
RAW_DIR.mkdir(parents=True, exist_ok=True)
OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.FileHandler(LOG_PATH, encoding="utf-8"), logging.StreamHandler()],
)
log = logging.getLogger("sud")

BASE = "https://sud.gov.kz"
SEARCH_URL = f"{BASE}/rus/bank"

# Small sample of category keywords covering common civil / labor / admin cases.
SAMPLE_CATEGORIES: list[tuple[str, str]] = [
    ("labor_disputes", "трудовой спор"),
    ("administrative_offenses", "административное правонарушение"),
    ("civil_disputes", "гражданский спор"),
    ("inheritance", "наследство"),
    ("housing", "жилищный спор"),
]

CAPTCHA_MARKERS = (
    "g-recaptcha",
    "captcha_response",
    "please verify",
    "проверка безопасности",
    "Bot Detection",
    "captcha-image",
)


def looks_like_captcha_wall(html: str) -> bool:
    """True when the page is an anti-bot challenge (not just the sitewide reCAPTCHA loader).

    The sud.gov.kz base pages always load `recaptcha/api.js` and render a
    hidden feedback form with `captcha_sid`/`captcha_response`; that alone
    is not a block. We treat the page as blocked only when the actual
    court-cases search form has disappeared or an interstitial appears.
    """
    if "_court_cases_bank" in html:
        # search form is still present → not blocked
        return False
    interstitials = (
        "captcha-image",
        "Проверьте, что вы не робот",
        "Access Denied",
        "Доступ запрещен",
        "заблокирован",
        "Please enable JavaScript",
    )
    return any(marker in html for marker in interstitials)


def try_playwright_scrape(max_per_category: int, per_page_delay: float) -> int:
    try:
        from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
    except ImportError:
        log.error(
            "playwright is not installed. Install with:  "
            "pip install playwright && playwright install chromium"
        )
        return 0

    written = 0
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            locale="ru-RU",
            ignore_https_errors=True,
        )
        page = ctx.new_page()

        empty_streak = 0
        for category_key, keyword in SAMPLE_CATEGORIES:
            log.info("category=%s keyword=%r", category_key, keyword)
            try:
                page.goto(SEARCH_URL, wait_until="domcontentloaded", timeout=45000)
            except PWTimeout:
                log.error("navigation timeout on %s", SEARCH_URL)
                break

            body_html = page.content()
            if looks_like_captcha_wall(body_html):
                log.error("BLOCKED: CAPTCHA wall detected on search page — stopping")
                (RAW_DIR / "blocked.html").write_text(body_html, encoding="utf-8")
                break

            # Fill the visible fields belonging to the search form.
            try:
                page.locator("form input[name='keywords']").first.fill(keyword)
                page.locator("form input[name='op']").first.click(timeout=15000)
            except PWTimeout:
                log.error("could not submit search form for %s", keyword)
                break

            # Wait for network to settle after form post.
            try:
                page.wait_for_load_state("networkidle", timeout=15000)
            except PWTimeout:
                pass

            time.sleep(per_page_delay)

            html = page.content()
            (RAW_DIR / f"results.{category_key}.html").write_text(html, encoding="utf-8")

            if looks_like_captcha_wall(html):
                log.error("BLOCKED: CAPTCHA wall after submit — stopping (category=%s)", category_key)
                break

            case_hrefs: list[str] = []
            for a in page.locator("a").all():
                try:
                    href = a.get_attribute("href") or ""
                except Exception:
                    continue
                if href.startswith("/rus/bank/") and href != "/rus/bank":
                    case_hrefs.append(href if href.startswith("http") else BASE + href)

            case_hrefs = list(dict.fromkeys(case_hrefs))[:max_per_category]
            log.info("category=%s found %d candidate case links", category_key, len(case_hrefs))

            if not case_hrefs:
                empty_streak += 1
                if empty_streak >= 2:
                    log.error(
                        "no result rows appeared for 2 categories in a row — "
                        "likely silent anti-bot; stopping"
                    )
                    break
                continue
            empty_streak = 0

            with OUT_PATH.open("a", encoding="utf-8") as out:
                for url in case_hrefs:
                    try:
                        page.goto(url, wait_until="domcontentloaded", timeout=45000)
                    except PWTimeout:
                        log.warning("case page timeout %s", url)
                        continue
                    case_html = page.content()
                    if looks_like_captcha_wall(case_html):
                        log.error("BLOCKED at case page %s — stopping", url)
                        return written
                    rec = parse_case(case_html, url, category_key)
                    if rec is None:
                        continue
                    out.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    out.flush()
                    written += 1
                    time.sleep(per_page_delay)

        browser.close()
    return written


def parse_case(html: str, url: str, category: str) -> dict | None:
    try:
        from bs4 import BeautifulSoup
    except ImportError:
        log.error("beautifulsoup4 is required")
        return None
    soup = BeautifulSoup(html, "lxml")
    body = soup.find(id="content") or soup.find("main") or soup
    text = body.get_text("\n")
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    if len(lines) < 5:
        return None
    # Best-effort field extraction — the bank's case pages are unstructured.
    case_id = None
    court = None
    date = None
    for line in lines[:40]:
        if not case_id and re.match(r"^№\s*\d+", line):
            case_id = line
        if not court and ("суд" in line.lower() or "сот" in line.lower()) and len(line) < 200:
            court = line
        if not date:
            m = re.search(r"\b(\d{2}[./-]\d{2}[./-]\d{4})\b", line)
            if m:
                date = m.group(1)
    return {
        "case_id": case_id or url.rsplit("/", 1)[-1],
        "court": court or "",
        "date": date,
        "category": category,
        "full_text": "\n".join(lines),
        "outcome_summary": None,
        "source_url": url,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-category", type=int, default=5,
                    help="max case pages to fetch per sampled category")
    ap.add_argument("--delay", type=float, default=1.5)
    args = ap.parse_args()

    log.info("=== sud.gov.kz scrape start ===")
    log.info("this site enforces reCAPTCHA sitewide; expect the scrape to abort")

    written = try_playwright_scrape(args.per_category, args.delay)
    log.info("done; wrote %d records to %s", written, OUT_PATH)
    return 0


if __name__ == "__main__":
    sys.exit(main())
