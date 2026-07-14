"""Scrape egov.kz government service descriptions.

Discovery: `https://egov.kz/sitemap.xml` enumerates all service URLs for
the /ru/, /kk/, and /en/ locales (2500+ total, ~840 per language). The
service pages are server-rendered HTML — no JS execution needed, so we
use requests/BeautifulSoup instead of Playwright.

Each service page has labelled sections (service name, receiving body,
recipients, cost, time, required docs, steps, whether an EDS/ЭЦП is
required). We extract the labelled blocks by scanning the plain-text
projection of the page.
"""

from __future__ import annotations

import argparse
import json
import logging
import random
import re
import sys
import time
import urllib3
from dataclasses import dataclass, field
from pathlib import Path

import requests
from bs4 import BeautifulSoup

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw" / "egov"
OUT_PATH = ROOT / "data" / "processed" / "egov_services.jsonl"
LOG_PATH = ROOT / "logs" / "egov_scrape.log"
RAW_DIR.mkdir(parents=True, exist_ok=True)
OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.FileHandler(LOG_PATH, encoding="utf-8"), logging.StreamHandler()],
)
log = logging.getLogger("egov")

BASE = "https://egov.kz"
SITEMAP_URL = f"{BASE}/sitemap.xml"
USER_AGENT = "kz-legal-rag/0.1 (+research; kausarnurgali2@gmail.com)"
MIN_DELAY_SEC = 1.0
MAX_DELAY_SEC = 2.0
REQUEST_TIMEOUT = 30


def polite_sleep() -> None:
    time.sleep(random.uniform(MIN_DELAY_SEC, MAX_DELAY_SEC))


# Section labels per language. The RIGHT-hand label list is used to know
# where each section ENDS: the next occurrence of any labelled line
# terminates the current section.
LABELS = {
    "ru": {
        "recipient": ["Получатели услуги", "Получатель услуги"],
        "cost": ["Стоимость услуги", "Стоимость"],
        "term": ["Срок оказания услуги"],
        "body": ["Государственный орган"],
        "delivery": ["Способы предоставления услуги"],
        "docs": [
            "Перечень необходимых документов",
            "Необходимые документы",
            "Список необходимых документов",
        ],
        "steps": [
            "Как получить услугу онлайн",
            "Как получить услугу",
            "Как подать обращение через портал",
            "Как подать обращение через портал e-otinish",
        ],
        "steps_offline": [
            "Как получить услугу в Государственном органе",
            "Как получить услугу в ЦОНе",
            "Как получить услугу в НАО",
        ],
        "full_name": ["Полное наименование услуги"],
        "extra": ["Дополнительно"],
        "result": ["Результат оказания услуги", "Результат"],
    },
    "kk": {
        "recipient": ["Қызметті алушылар", "Қызметті алушы"],
        "cost": ["Қызмет құны", "Құны"],
        "term": ["Қызмет көрсету мерзімі"],
        "body": ["Мемлекеттік орган"],
        "delivery": ["Қызметті ұсыну тәсілдері"],
        "docs": ["Қажетті құжаттар тізбесі", "Қажетті құжаттар"],
        "steps": ["Қызметті онлайн қалай алуға болады", "Қызметті қалай алуға болады"],
        "full_name": ["Қызметтің толық атауы"],
        "extra": ["Қосымша"],
        "result": ["Қызмет көрсету нәтижесі"],
    },
}

# Labels that indicate an ЭЦП/ЭЦҚ (digital signature) is required.
EDS_MARKERS = ("ЭЦП", "ЭЦҚ", "электронной цифровой подписью", "цифровой подпис", "цифрлық қол")


def all_labels(lang: str) -> list[str]:
    out: list[str] = []
    for key, variants in LABELS[lang].items():
        out.extend(variants)
    return out


def _norm_label(s: str) -> str:
    return s.rstrip(":：  \t").strip().lower()


def find_section(text_lines: list[str], targets: list[str], stop_labels: list[str]) -> str:
    """Return joined lines under the first matched target label, up to next stop label."""
    norm_targets = {_norm_label(t) for t in targets}
    norm_stops = {_norm_label(s) for s in stop_labels}

    start = None
    for i, line in enumerate(text_lines):
        if _norm_label(line) in norm_targets:
            start = i + 1
            break
    if start is None:
        return ""
    chunk: list[str] = []
    for j in range(start, len(text_lines)):
        line = text_lines[j].strip()
        if _norm_label(line) in norm_stops:
            break
        chunk.append(line)
    return "\n".join(c for c in chunk if c).strip()


def raw_path_for(service_slug: str, lang: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", service_slug)
    return RAW_DIR / f"{safe}.{lang}.html"


def load_sitemap(session: requests.Session) -> list[str]:
    cache = RAW_DIR / "sitemap.xml"
    if cache.exists() and cache.stat().st_size > 8192:
        xml = cache.read_text(encoding="utf-8")
    else:
        log.info("GET %s", SITEMAP_URL)
        r = session.get(SITEMAP_URL, timeout=REQUEST_TIMEOUT, verify=False)
        r.raise_for_status()
        xml = r.text
        cache.write_text(xml, encoding="utf-8")
        polite_sleep()
    urls = re.findall(r"<loc>([^<]+)</loc>", xml)
    services = [u for u in urls if "/cms/" in u and "/services/" in u and ("/ru/" in u or "/kk/" in u)]
    log.info("sitemap yielded %d service URLs", len(services))
    return services


def fetch_service(url: str, session: requests.Session) -> str | None:
    parts = url.rstrip("/").split("/")
    slug, lang = parts[-1], parts[-3]  # /cms/{lang}/services/{slug}
    cache = raw_path_for(slug, lang)
    if cache.exists() and cache.stat().st_size > 4096:
        return cache.read_text(encoding="utf-8")

    try:
        r = session.get(url, timeout=REQUEST_TIMEOUT, verify=False)
    except requests.RequestException as exc:
        log.error("GET failed %s: %s", url, exc)
        return None
    finally:
        polite_sleep()

    if r.status_code == 404:
        log.warning("404 %s", url)
        return None
    if r.status_code >= 400:
        log.error("HTTP %s for %s", r.status_code, url)
        return None
    r.encoding = r.encoding or "utf-8"
    html = r.text
    if len(html) < 8000:
        log.warning("small body (%d) for %s", len(html), url)
    cache.write_text(html, encoding="utf-8")
    return html


# --- DOM-based section extraction ----------------------------------------
#
# egov.kz service pages follow a Drupal field pattern:
#   <div class="field-label">Стоимость услуги</div>
#   <div class="field-items"><div class="field-item even">Бесплатно</div></div>
# and per-instruction blocks use a bolded header (`<strong>` / `<h2>`) sitting
# next to an <ol>/<ul> that lists the actual steps or docs.
#
# We extract each labelled datum by traversing the DOM directly. That stops
# the two prior bugs:
#   * cost/term no longer bleed the service_name from a later heading, because
#     we take only the `.field-items` sibling — not everything on the page
#     until the next label.
#   * steps/docs no longer split on inline <a>/<strong> tags, because we call
#     get_text(' ', strip=True) on each <li> as one atomic unit.


def _norm(s: str) -> str:
    return s.rstrip(":：  \t").strip().lower()


def _field_items_for(content, label_variants: list[str]) -> str:
    """Return the .field-items text for the FIRST field-label matching any variant."""
    targets = {_norm(v) for v in label_variants}
    for lbl in content.find_all("div", class_="field-label"):
        if _norm(lbl.get_text(" ", strip=True)) in targets:
            items = lbl.find_next_sibling("div", class_="field-items") \
                    or lbl.find_next_sibling(class_="field-items")
            if items is not None:
                # Prefer explicit .field-item children; fall back to whole block text.
                item_nodes = items.find_all(class_="field-item")
                if item_nodes:
                    parts = [n.get_text(" ", strip=True) for n in item_nodes]
                    return "\n".join(p for p in parts if p)
                return items.get_text(" ", strip=True)
    return ""


def _list_after_header(content, label_variants: list[str], cap: int = 60) -> list[str]:
    """Find a header matching any variant, walk to the next <ol>/<ul>, return one string per <li>.

    Uses `.get_text(' ', strip=True)` on each <li> so inline <a>, <strong>,
    <em> etc. are concatenated into ONE string — not split into fragments.
    """
    targets = {_norm(v) for v in label_variants}
    # Search all candidate header-like elements
    for hdr in content.find_all(["h1", "h2", "h3", "h4", "strong", "b", "p"]):
        if _norm(hdr.get_text(" ", strip=True)) not in targets:
            continue
        # Walk siblings/descendants forward until we find an ordered/unordered list.
        cursor = hdr
        for _ in range(80):
            cursor = cursor.find_next()
            if cursor is None:
                break
            if cursor.name in ("h1", "h2", "h3"):
                # Different section reached before we found a list.
                break
            if cursor.name in ("ol", "ul"):
                items: list[str] = []
                for li in cursor.find_all("li", recursive=False):
                    # ONE <li> == ONE array element. Inline tags flattened.
                    txt = li.get_text(" ", strip=True)
                    txt = re.sub(r"\s+", " ", txt).strip(" •-·")
                    if txt:
                        items.append(txt)
                    if len(items) >= cap:
                        break
                return items
        # No matching list found under this header; keep searching other headers.
    return []


def _find_breadcrumb_category(content, lang: str, service_name: str) -> str | None:
    """Extract category from breadcrumb navigation, not from arbitrary early lines."""
    for nav in content.find_all(["nav", "ul", "ol", "div"], class_=re.compile(r"breadcrumb", re.I)):
        parts = [a.get_text(" ", strip=True) for a in nav.find_all("a")]
        parts = [p for p in parts if p and p != service_name]
        crumbs = [p for p in parts if p.lower() not in ("главная", "басты бет", "home")]
        if crumbs:
            return crumbs[-1]
    return None


def parse_service(html: str, url: str) -> dict | None:
    parts = url.rstrip("/").split("/")
    slug, lang = parts[-1], parts[-3]

    soup = BeautifulSoup(html, "lxml")
    h1 = soup.find("h1")
    service_name = h1.get_text(" ", strip=True) if h1 else ""

    content = soup.find(class_="content")
    if content is None:
        return None
    for tag in content.find_all(["script", "style"]):
        tag.decompose()

    labels = LABELS.get(lang)
    if labels is None:
        return None

    # DOM-based section extraction — each read is bounded to its own DOM subtree.
    body = _field_items_for(content, labels["body"])
    recipient = _field_items_for(content, labels["recipient"])
    cost = _field_items_for(content, labels["cost"])
    term = _field_items_for(content, labels["term"])
    delivery = _field_items_for(content, labels["delivery"])
    full_name = _field_items_for(content, labels["full_name"])
    result_blob = _field_items_for(content, labels["result"])

    # Steps / docs live under a bolded header, followed by an <ol>/<ul>.
    steps = _list_after_header(content, labels["steps"])
    required_docs = _list_after_header(content, labels["docs"])

    # Description: prefer "Полное наименование услуги" section, then h1 title.
    description = full_name or service_name

    category = _find_breadcrumb_category(content, lang, service_name)

    # ЭЦП/ЭЦҚ detection — from the DOM plaintext, not from the arbitrary line pool.
    full_text = content.get_text(" ", strip=True)
    requires_eds: bool | None = True if any(m in full_text for m in EDS_MARKERS) else None

    if not service_name and not description and not steps and not required_docs:
        return None

    return {
        "service_name": service_name,
        "category": category,
        "description": description,
        "required_docs": required_docs,
        "steps": steps,
        "requires_eds": requires_eds,
        "lang": lang,
        "source_url": url,
        # Extra fields kept alongside the required schema for downstream use.
        "cost": cost or None,
        "term": term or None,
        "government_body": body or None,
        "delivery": delivery or None,
        "result_of_service": result_blob or None,
    }


def load_seen() -> set[tuple[str, str]]:
    if not OUT_PATH.exists():
        return set()
    seen: set[tuple[str, str]] = set()
    with OUT_PATH.open("r", encoding="utf-8") as fh:
        for line in fh:
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            key = (obj.get("source_url"), obj.get("lang"))
            if all(key):
                seen.add(key)  # type: ignore[arg-type]
    return seen


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="max services per language (0 = all)")
    args = ap.parse_args()

    session = requests.Session()
    session.headers.update({
        "User-Agent": USER_AGENT,
        "Accept-Language": "ru,kk;q=0.9,en;q=0.5",
    })

    urls = load_sitemap(session)
    # Group by language for balanced sampling under --limit.
    by_lang: dict[str, list[str]] = {"ru": [], "kk": []}
    for u in urls:
        if "/cms/ru/services/" in u:
            by_lang["ru"].append(u)
        elif "/cms/kk/services/" in u:
            by_lang["kk"].append(u)

    if args.limit:
        for lang in by_lang:
            by_lang[lang] = by_lang[lang][: args.limit]

    seen = load_seen()
    log.info("already processed: %d records", len(seen))

    written = 0
    with OUT_PATH.open("a", encoding="utf-8") as out:
        for lang, batch in by_lang.items():
            log.info("=== lang=%s services=%d ===", lang, len(batch))
            for i, url in enumerate(batch, 1):
                if (url, lang) in seen:
                    continue
                html = fetch_service(url, session)
                if html is None:
                    continue
                try:
                    rec = parse_service(html, url)
                except Exception:  # noqa: BLE001
                    log.exception("parse failed for %s", url)
                    continue
                if rec is None:
                    log.warning("empty parse for %s", url)
                    continue
                out.write(json.dumps(rec, ensure_ascii=False) + "\n")
                out.flush()
                seen.add((url, lang))
                written += 1
                if i % 25 == 0:
                    log.info("progress lang=%s %d/%d", lang, i, len(batch))
    log.info("done; wrote %d new service records to %s", written, OUT_PATH)
    return 0


if __name__ == "__main__":
    sys.exit(main())
