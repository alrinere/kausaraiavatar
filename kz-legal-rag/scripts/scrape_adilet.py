"""Scrape Republic of Kazakhstan legal codes from adilet.zan.kz.

Downloads Russian and Kazakh HTML for each configured law, splits into
articles, strips boilerplate, and appends one JSON object per article to
data/processed/laws.jsonl.

Idempotent: raw HTML is cached under data/raw/adilet/ and processed
(law_id, article_num, lang) triples are deduped on rerun.
"""

from __future__ import annotations

import hashlib
import json
import logging
import random
import re
import sys
import time
import urllib3
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator

import requests
from bs4 import BeautifulSoup

# adilet.zan.kz uses a certificate chain that many clients cannot verify.
# We opt into insecure TLS with a suppressed warning; content is public.
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw" / "adilet"
PROCESSED_PATH = ROOT / "data" / "processed" / "laws.jsonl"
LOG_PATH = ROOT / "logs" / "adilet_scrape.log"

RAW_DIR.mkdir(parents=True, exist_ok=True)
PROCESSED_PATH.parent.mkdir(parents=True, exist_ok=True)
LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.FileHandler(LOG_PATH, encoding="utf-8"), logging.StreamHandler()],
)
log = logging.getLogger("adilet")


@dataclass(frozen=True)
class LawSpec:
    law_id: str
    ru_name: str
    kk_name: str


# Document IDs verified against adilet.zan.kz on 2026-07-10.
LAWS: list[LawSpec] = [
    LawSpec("K940001000_", "Гражданский кодекс РК (Общая часть)", "Қазақстан Республикасының Азаматтық кодексі (Жалпы бөлім)"),
    LawSpec("K990000409_", "Гражданский кодекс РК (Особенная часть)", "Қазақстан Республикасының Азаматтық кодексі (Ерекше бөлім)"),
    LawSpec("K1500000414", "Трудовой кодекс РК", "Қазақстан Республикасының Еңбек кодексі"),
    LawSpec("K2500000214", "Налоговый кодекс РК", "Қазақстан Республикасының Салық кодексі"),
    LawSpec("K1400000235", "Кодекс РК об административных правонарушениях", "Қазақстан Республикасының Әкімшілік құқық бұзушылық туралы кодексі"),
    LawSpec("K1400000226", "Уголовный кодекс РК", "Қазақстан Республикасының Қылмыстық кодексі"),
    LawSpec("K1500000375", "Предпринимательский кодекс РК", "Қазақстан Республикасының Кәсіпкерлік кодексі"),
    LawSpec("K2300000224", "Социальный кодекс РК", "Қазақстан Республикасының Әлеуметтік кодексі"),
    LawSpec("K2600000255", "Цифровой кодекс РК", "Қазақстан Республикасының Цифрлық кодексі"),
    LawSpec("K1500000377", "Гражданский процессуальный кодекс РК", "Қазақстан Республикасының Азаматтық процестік кодексі"),
    LawSpec("Z2400000106", "Закон РК \"О государственных закупках\"", "\"Мемлекеттік сатып алулар туралы\" Қазақстан Республикасының Заңы"),
]

USER_AGENT = (
    "kz-legal-rag/0.1 (+research; contact: kausarnurgali2@gmail.com) "
    "Mozilla/5.0 (compatible)"
)
BASE_URL = "https://adilet.zan.kz"
MIN_DELAY_SEC = 1.0
MAX_DELAY_SEC = 2.0
REQUEST_TIMEOUT = 45


def polite_sleep() -> None:
    time.sleep(random.uniform(MIN_DELAY_SEC, MAX_DELAY_SEC))


def raw_path_for(law_id: str, lang: str) -> Path:
    return RAW_DIR / f"{law_id}.{lang}.html"


def fetch_document(law_id: str, lang: str, session: requests.Session) -> str | None:
    """Return HTML for the document, using disk cache when present."""
    cache = raw_path_for(law_id, lang)
    if cache.exists() and cache.stat().st_size > 1024:
        log.info("cache hit %s/%s", lang, law_id)
        return cache.read_text(encoding="utf-8")

    url = f"{BASE_URL}/{'rus' if lang == 'ru' else 'kaz'}/docs/{law_id}"
    log.info("GET %s", url)
    try:
        resp = session.get(url, timeout=REQUEST_TIMEOUT, verify=False)
    except requests.RequestException as exc:
        log.error("request failed %s: %s", url, exc)
        return None
    finally:
        polite_sleep()

    if resp.status_code == 404:
        log.error("404 %s", url)
        return None
    if resp.status_code >= 400:
        log.error("HTTP %s for %s", resp.status_code, url)
        return None

    resp.encoding = resp.encoding or "utf-8"
    html = resp.text
    # Two-part validity gate: (a) a real content body is always well over the
    # ~1 KiB error-page size; (b) both language editions carry at least one of
    # the branding markers. These are checked independently so the log clearly
    # says WHICH gate failed. See README "Known quirks: Adilet size gate".
    if len(html) < 4096:
        log.error("body too small (len=%d, <4096B) for %s", len(html), url)
        return None
    # "ИПС" is a Russian acronym present only on RU pages; "Әділет" is the
    # site name in Kazakh Cyrillic, present on both languages; the domain
    # literal is a last-resort catch-all.
    if not (("ИПС" in html) or ("Әділет" in html) or ("adilet.zan.kz" in html)):
        log.error("branding markers missing (len=%d) for %s — probable error page", len(html), url)
        return None

    cache.write_text(html, encoding="utf-8")
    return html


# Block-level HTML tags whose boundaries should map to line breaks in the
# extracted text. Inline tags (a, b, i, strong, em, span, sub, sup) are NOT
# on this list — their text stays on the same line as the surrounding words.
_BLOCK_TAGS = {
    "address", "article", "aside", "blockquote", "br", "dd", "div", "dl",
    "dt", "figure", "footer", "form", "h1", "h2", "h3", "h4", "h5", "h6",
    "header", "hr", "li", "main", "nav", "ol", "p", "pre", "section",
    "table", "td", "th", "tr", "ul",
}


def extract_body(html: str) -> str:
    """Return the article body text with paragraph breaks preserved.

    Inline elements — `<a>`, `<b>`, `<i>`, `<strong>`, `<em>`, `<span>` and
    friends — do NOT introduce line breaks; their text is concatenated with
    a single space into the surrounding sentence. This avoids the earlier
    artifact where the anchor text of a `<a>Законом</a>` link ended up on
    its own line, breaking a sentence like
    "…предусмотренных настоящим Кодексом и Законом Республики Казахстан…"
    into three fragments.
    """
    soup = BeautifulSoup(html, "lxml")
    node = soup.find("div", class_="text") or soup.find(id="text") or soup
    for tag in node.find_all(["script", "style"]):
        tag.decompose()
    # Explicit newline for every block-level boundary. We append a
    # NavigableString "\n" inside each block; subsequent get_text(' ')
    # then flattens inline tags with a space while preserving these
    # block-boundary newlines.
    for tag in list(node.find_all(True)):
        if tag.name in _BLOCK_TAGS:
            tag.append("\n")
    text = node.get_text(" ")
    # Collapse runs of horizontal whitespace within each line.
    lines = [re.sub(r"[ \t ]+", " ", ln).strip() for ln in text.split("\n")]
    return "\n".join(lines)


# Boilerplate lines that appear inside div.text at the top or bottom.
BOILERPLATE_PATTERNS = [
    re.compile(r"Информационно-правовая система"),
    re.compile(r"нормативных правовых актов"),
    re.compile(r"РГП на ПХВ.*Институт законодательства"),
    re.compile(r"©.*Республик[аи] Казахстан"),
    re.compile(r"Актуализировано по состоянию"),
    re.compile(r"Скачать документ"),
    re.compile(r"Читать в оригинале"),
    re.compile(r"Версия для печати"),
    re.compile(r"Отправить документ"),
    re.compile(r"Добавить в закладки"),
    re.compile(r"Уақытша сақтау"),
    re.compile(r"Ақпараттық-құқықтық жүйесі"),
    re.compile(r"РСС арналары"),
    re.compile(r"RSS"),
    re.compile(r"e-mail:", re.IGNORECASE),
]


def clean_lines(text: str) -> str:
    kept: list[str] = []
    for line in text.split("\n"):
        stripped = line.strip()
        if not stripped:
            kept.append("")
            continue
        if any(p.search(stripped) for p in BOILERPLATE_PATTERNS):
            continue
        kept.append(stripped)
    # collapse >2 consecutive blanks
    out: list[str] = []
    blank = 0
    for line in kept:
        if line:
            out.append(line)
            blank = 0
        else:
            blank += 1
            if blank <= 1:
                out.append("")
    return "\n".join(out).strip()


# Article-header regex; captures article number (possibly with -N modifier).
ARTICLE_RE_RU = re.compile(
    r"^\s*Статья\s+(\d+(?:[-–]\d+)?)\.\s*(.*)$", re.MULTILINE
)
ARTICLE_RE_KK = re.compile(
    r"^\s*(\d+(?:[-–]\d+)?)-бап\.\s*(.*)$", re.MULTILINE
)
CHAPTER_RE_RU = re.compile(r"^\s*Глава\s+(\d+(?:[-–]\d+)?)\.\s*(.*)$", re.MULTILINE)
CHAPTER_RE_KK = re.compile(r"^\s*(\d+(?:[-–]\d+)?)-тарау\.\s*(.*)$", re.MULTILINE)

DATE_FOOTNOTE_RE = re.compile(r"от\s+(\d{1,2})\s+([а-яё]+)\s+(\d{4})", re.IGNORECASE)
RU_MONTHS = {
    "января": 1, "февраля": 2, "марта": 3, "апреля": 4, "мая": 5, "июня": 6,
    "июля": 7, "августа": 8, "сентября": 9, "октября": 10, "ноября": 11, "декабря": 12,
}


def extract_effective_date(body: str) -> str | None:
    """Best-effort ISO date from footnote text near the top of the document."""
    head = body[:4000]
    m = DATE_FOOTNOTE_RE.search(head)
    if not m:
        return None
    day, month, year = m.group(1), m.group(2).lower(), m.group(3)
    mm = RU_MONTHS.get(month)
    if not mm:
        return None
    try:
        return f"{int(year):04d}-{mm:02d}-{int(day):02d}"
    except ValueError:
        return None


@dataclass
class Article:
    num: str
    title: str
    text: str
    chapter: str | None


def split_articles(body: str, lang: str) -> list[Article]:
    art_re = ARTICLE_RE_RU if lang == "ru" else ARTICLE_RE_KK
    chap_re = CHAPTER_RE_RU if lang == "ru" else CHAPTER_RE_KK

    # Build chapter index: pos -> chapter label
    chapter_at: list[tuple[int, str]] = []
    for m in chap_re.finditer(body):
        label = m.group(2).strip() or (f"Глава {m.group(1)}" if lang == "ru" else f"{m.group(1)}-тарау")
        chapter_at.append((m.start(), label))

    def chapter_for(pos: int) -> str | None:
        prev = None
        for p, label in chapter_at:
            if p <= pos:
                prev = label
            else:
                break
        return prev

    matches = list(art_re.finditer(body))
    articles: list[Article] = []
    for i, m in enumerate(matches):
        num = m.group(1).replace("–", "-")
        title = m.group(2).strip()
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(body)
        text = body[start:end].strip()
        # If body starts with the rest of the title on next lines, keep it — the
        # split already put article headline outside `text`. Strip trailing
        # cross-reference boilerplate blocks.
        text = re.sub(r"\n{3,}", "\n\n", text)
        if not text or len(text) < 5:
            continue
        articles.append(Article(num=num, title=title, text=text, chapter=chapter_for(m.start())))
    return articles


def already_processed_keys() -> set[tuple[str, str, str]]:
    if not PROCESSED_PATH.exists():
        return set()
    keys: set[tuple[str, str, str]] = set()
    with PROCESSED_PATH.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            key = (obj.get("law_id"), obj.get("article_num"), obj.get("lang"))
            if all(key):
                keys.add(key)  # type: ignore[arg-type]
    return keys


def iter_records(law: LawSpec, session: requests.Session) -> Iterator[dict]:
    for lang in ("ru", "kk"):
        html = fetch_document(law.law_id, lang, session)
        if html is None:
            log.warning("skip %s/%s: no body", lang, law.law_id)
            continue
        body = clean_lines(extract_body(html))
        date_eff = extract_effective_date(body)
        articles = split_articles(body, lang)
        log.info("parsed %s/%s -> %d articles", lang, law.law_id, len(articles))
        for art in articles:
            yield {
                "law_id": law.law_id,
                "law_name": law.ru_name if lang == "ru" else law.kk_name,
                "article_num": art.num,
                "chapter": art.chapter,
                "text": (art.title + "\n\n" + art.text) if art.title else art.text,
                "lang": lang,
                "date_effective": date_eff,
                "source_url": f"{BASE_URL}/{'rus' if lang=='ru' else 'kaz'}/docs/{law.law_id}",
            }


def main(argv: list[str]) -> int:
    session = requests.Session()
    session.headers.update({
        "User-Agent": USER_AGENT,
        "Accept-Language": "ru,kk;q=0.9,en;q=0.5",
    })

    processed_keys = already_processed_keys()
    log.info("existing processed records: %d", len(processed_keys))

    written = 0
    with PROCESSED_PATH.open("a", encoding="utf-8") as out:
        for law in LAWS:
            log.info("=== %s (%s) ===", law.law_id, law.ru_name)
            try:
                for rec in iter_records(law, session):
                    key = (rec["law_id"], rec["article_num"], rec["lang"])
                    if key in processed_keys:
                        continue
                    out.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    out.flush()
                    processed_keys.add(key)
                    written += 1
            except Exception:  # noqa: BLE001 — log and continue
                log.exception("failure while processing %s", law.law_id)
    log.info("done; wrote %d new article records to %s", written, PROCESSED_PATH)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
