"""Scrape zqai.kz for legal QA content.

Reality check (verified 2026-07-10): the zqai.kz SPA no longer exposes
`/ru/questions` or `/kk/questions`. The only public API endpoints are
`/api/news?lang=…` and `/api/events?lang=…`. This script:

  1. Attempts the documented `/{ru,kk}/questions` and `/api/questions`
     endpoints and logs whether they respond.
  2. Falls back to `/api/news` (which contains institute-authored legal
     briefings the QA assistant can use as reference material) and
     converts each item into the requested QA-pair schema where
     `question` is the article headline and `answer` is the body.

If the QA endpoint is re-enabled in the future, drop the `--news`
flag and prefer real QA output. See README, "Known gaps".
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import random
import sys
import time
import urllib3
from pathlib import Path

import requests

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw" / "zqai"
OUT_PATH = ROOT / "data" / "processed" / "qa_pairs.jsonl"
LOG_PATH = ROOT / "logs" / "zqai_scrape.log"
RAW_DIR.mkdir(parents=True, exist_ok=True)
OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.FileHandler(LOG_PATH, encoding="utf-8"), logging.StreamHandler()],
)
log = logging.getLogger("zqai")

BASE = "https://zqai.kz"
USER_AGENT = "kz-legal-rag/0.1 (+research; kausarnurgali2@gmail.com)"
MIN_DELAY_SEC = 1.0
MAX_DELAY_SEC = 2.0


def polite_sleep() -> None:
    time.sleep(random.uniform(MIN_DELAY_SEC, MAX_DELAY_SEC))


def qhash(text: str) -> str:
    return hashlib.sha1(text.strip().encode("utf-8")).hexdigest()


def load_seen() -> set[str]:
    if not OUT_PATH.exists():
        return set()
    seen: set[str] = set()
    with OUT_PATH.open("r", encoding="utf-8") as fh:
        for line in fh:
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            q = obj.get("question") or ""
            seen.add(qhash(q))
    return seen


def probe_questions_endpoint(session: requests.Session) -> bool:
    """Return True if the documented /questions endpoint is live and lists QA."""
    ok = False
    for lang, path in (("ru", "/ru/questions"), ("kk", "/kk/questions"),
                       ("ru", "/api/questions?lang=ru"), ("kk", "/api/questions?lang=kk")):
        url = BASE + path
        try:
            r = session.get(url, timeout=25, verify=False)
        except requests.RequestException as exc:
            log.warning("probe %s failed: %s", url, exc)
            continue
        finally:
            polite_sleep()
        if r.status_code == 404:
            log.info("probe %s -> 404 (endpoint absent)", url)
            continue
        # SPA shell returns 200 with empty body; real API returns JSON.
        ct = r.headers.get("content-type", "")
        if "application/json" in ct and r.text.strip().startswith(("[", "{")):
            log.info("probe %s -> JSON (len=%d)", url, len(r.text))
            ok = True
    return ok


def fetch_news(lang: str, session: requests.Session, limit: int = 500) -> list[dict]:
    url = f"{BASE}/api/news?limit={limit}&lang={lang}"
    log.info("GET %s", url)
    try:
        r = session.get(url, timeout=30, verify=False)
    except requests.RequestException as exc:
        log.error("news fetch failed %s: %s", url, exc)
        return []
    finally:
        polite_sleep()
    if r.status_code != 200:
        log.error("news HTTP %s for %s", r.status_code, url)
        return []
    try:
        data = r.json()
    except ValueError as exc:
        log.error("news JSON decode failed: %s", exc)
        return []
    if not isinstance(data, list):
        log.error("unexpected news payload shape: %r", type(data))
        return []
    (RAW_DIR / f"news.{lang}.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    log.info("news %s -> %d items", lang, len(data))
    return data


def news_to_qa(item: dict, lang: str) -> dict | None:
    title = (item.get("title") or "").strip()
    content = (item.get("content") or "").strip()
    if not title or not content:
        return None
    return {
        "question": title,
        "answer": content,
        "date": (item.get("created_at") or "").split("T")[0] or None,
        "topic_category": None,
        "lang": lang,
        "source": "zqai",
        "source_url": f"{BASE}/news/{item.get('id')}",
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--news", action="store_true", default=True,
                    help="fall back to /api/news when /questions is absent (default: on)")
    ap.add_argument("--no-news", dest="news", action="store_false")
    ap.add_argument("--limit", type=int, default=500)
    args = ap.parse_args()

    session = requests.Session()
    session.headers.update({
        "User-Agent": USER_AGENT,
        "Accept": "application/json, text/html;q=0.9",
        "Accept-Language": "ru,kk;q=0.9,en;q=0.5",
    })

    seen = load_seen()
    log.info("existing QA records: %d", len(seen))

    has_qa_endpoint = probe_questions_endpoint(session)
    if not has_qa_endpoint:
        log.warning(
            "zqai.kz /questions endpoint is not exposed; falling back to /api/news"
        )

    written = 0
    with OUT_PATH.open("a", encoding="utf-8") as out:
        if args.news:
            for lang in ("ru", "kk"):
                for item in fetch_news(lang, session, limit=args.limit):
                    rec = news_to_qa(item, lang)
                    if rec is None:
                        continue
                    h = qhash(rec["question"])
                    if h in seen:
                        continue
                    out.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    out.flush()
                    seen.add(h)
                    written += 1
    log.info("done; wrote %d new QA records to %s", written, OUT_PATH)
    return 0


if __name__ == "__main__":
    sys.exit(main())
