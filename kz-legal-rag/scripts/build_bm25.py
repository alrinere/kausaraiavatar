"""Build a BM25 index over all *_chunked.jsonl.

Writes: data/vectordb/bm25.pkl  (BM25Okapi + aligned ids + id→meta map)

Idempotent: skips rebuild when the pickle is newer than every JSONL
source file it was built from.

Chunk ids MUST match the ids that `build_index.py` assigns to the
Chroma collection, so the hybrid retriever can look up documents by the
same id in either backend.
"""

from __future__ import annotations

import json
import pickle
import sys
import time
from pathlib import Path

from hybrid_retriever import tokenize

ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = ROOT / "data" / "processed"
DB_DIR = ROOT / "data" / "vectordb"
INDEX_PATH = DB_DIR / "bm25.pkl"

# Same file order as build_index.py to keep ids aligned.
CHUNK_FILES: list[tuple[str, str]] = [
    ("laws", "laws_chunked.jsonl"),
    ("qa_pairs", "qa_pairs_chunked.jsonl"),
    ("egov_services", "egov_services_chunked.jsonl"),
]


def chunk_text_from(obj: dict, source: str) -> str:
    txt = obj.get("chunk_text")
    if txt:
        return str(txt)
    if source == "laws":
        return str(obj.get("text") or "")
    if source == "qa_pairs":
        return f"{obj.get('question') or ''}\n{obj.get('answer') or ''}".strip()
    if source == "egov_services":
        parts = [
            obj.get("service_name") or "",
            obj.get("description") or "",
            "\n".join(obj.get("steps") or []),
        ]
        return "\n".join(p for p in parts if p).strip()
    return ""


def iter_chunks():
    for source, fname in CHUNK_FILES:
        path = PROCESSED_DIR / fname
        if not path.exists():
            continue
        row_ix = 0
        with path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                text = chunk_text_from(obj, source)
                if not text:
                    continue
                meta = {
                    "source": source,
                    "law_id": obj.get("law_id") or obj.get("source_law_id") or "",
                    "law_name": obj.get("law_name") or obj.get("service_name") or "",
                    "article_num": str(obj.get("article_num") or obj.get("source_article_num") or ""),
                    "lang": obj.get("lang") or "",
                    "source_url": obj.get("source_url") or "",
                    "chunk_index": int(obj.get("chunk_index") or 0),
                    "status": obj.get("status") or "",
                }
                uid = f"{source}:{row_ix}"
                row_ix += 1
                yield uid, text, meta


def newest_source_mtime() -> float:
    latest = 0.0
    for _, fname in CHUNK_FILES:
        p = PROCESSED_DIR / fname
        if p.exists():
            latest = max(latest, p.stat().st_mtime)
    return latest


def main() -> int:
    if INDEX_PATH.exists() and INDEX_PATH.stat().st_mtime > newest_source_mtime():
        print(f"[bm25] up to date: {INDEX_PATH}")
        return 0
    if INDEX_PATH.exists():
        print("[bm25] stale index — rebuilding")

    print("[bm25] scanning and tokenizing …")
    ids: list[str] = []
    tokenized: list[list[str]] = []
    id_to_meta: dict[str, dict] = {}

    t = time.time()
    for uid, text, meta in iter_chunks():
        ids.append(uid)
        tokenized.append(tokenize(text))
        id_to_meta[uid] = meta
    print(f"[bm25] {len(ids)} chunks tokenized in {time.time()-t:.1f}s")

    if not ids:
        print("[bm25] no chunks found — nothing to index")
        return 1

    print("[bm25] building BM25Okapi index …")
    t = time.time()
    from rank_bm25 import BM25Okapi
    bm25 = BM25Okapi(tokenized)
    print(f"[bm25] index built in {time.time()-t:.1f}s")

    DB_DIR.mkdir(parents=True, exist_ok=True)
    with INDEX_PATH.open("wb") as fh:
        pickle.dump({"bm25": bm25, "ids": ids, "id_to_meta": id_to_meta}, fh)
    print(f"[bm25] wrote {INDEX_PATH} ({INDEX_PATH.stat().st_size/1024/1024:.1f} MiB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
