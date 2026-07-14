"""Embed every chunk in data/processed/*_chunked.jsonl and store in ChromaDB.

Reads: data/processed/{laws,qa_pairs,egov_services}_chunked.jsonl
Writes: data/vectordb/  (Chroma PersistentClient with the "kz_legal_rag"
collection, cosine metric)

Embedding model: intfloat/multilingual-e5-large — strong multilingual
performance on Kazakh+Russian. e5 models require prefixes:
  * documents get "passage: " prepended
  * queries get "query: "  prepended (done in ask.py)

Idempotency: if the collection already exists with exactly the expected
row count, indexing is skipped. Otherwise the collection is reset and
rebuilt from scratch — reindexing is deterministic on the chunked JSONL.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parent.parent
PROCESSED_DIR = ROOT / "data" / "processed"
DB_DIR = ROOT / "data" / "vectordb"
LOG_PATH = ROOT / "logs" / "build_index.log"
DB_DIR.mkdir(parents=True, exist_ok=True)
LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.FileHandler(LOG_PATH, encoding="utf-8"), logging.StreamHandler()],
)
log = logging.getLogger("index")

MODEL_NAME = "intfloat/multilingual-e5-base"
COLLECTION_NAME = "kz_legal_rag"

# (source_tag, filename) — court_cases is skipped: empty upstream.
CHUNK_FILES: list[tuple[str, str]] = [
    ("laws", "laws_chunked.jsonl"),
    ("qa_pairs", "qa_pairs_chunked.jsonl"),
    ("egov_services", "egov_services_chunked.jsonl"),
]

# Chroma metadata values must be primitive (str/int/float/bool/None).
def _prim(v) -> str | int | float | bool:
    if v is None:
        return ""
    if isinstance(v, (str, int, float, bool)):
        return v
    return str(v)


def build_metadata(source: str, obj: dict) -> dict:
    """Extract the metadata fields specified in the task spec."""
    law_id = obj.get("law_id") or obj.get("source_law_id") or ""
    law_name = obj.get("law_name") or obj.get("service_name") or ""
    article_num = obj.get("article_num") or obj.get("source_article_num") or ""
    return {
        "source": source,
        "law_id": _prim(law_id),
        "law_name": _prim(law_name),
        "article_num": _prim(str(article_num)),
        "lang": _prim(obj.get("lang") or ""),
        "source_url": _prim(obj.get("source_url") or ""),
        "status": _prim(obj.get("status") or ""),
        "chunk_index": int(obj.get("chunk_index") or 0),
    }


def chunk_text_from(obj: dict, source: str) -> str:
    """Return the text to embed. Prefers explicit `chunk_text`."""
    txt = obj.get("chunk_text")
    if txt:
        return str(txt)
    # Fallback shapes (should not occur with the current chunker, but be safe).
    if source == "laws":
        return str(obj.get("text") or "")
    if source == "qa_pairs":
        q = obj.get("question") or ""
        a = obj.get("answer") or ""
        return f"{q}\n{a}".strip()
    if source == "egov_services":
        parts = [
            obj.get("service_name") or "",
            obj.get("description") or "",
            "\n".join(obj.get("steps") or []),
        ]
        return "\n".join(p for p in parts if p).strip()
    return ""


def iter_chunks() -> Iterable[tuple[str, str, dict]]:
    """Yield (unique_id, text, metadata) triples for every chunk."""
    for source, fname in CHUNK_FILES:
        path = PROCESSED_DIR / fname
        if not path.exists():
            log.warning("skip missing %s", path)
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
                meta = build_metadata(source, obj)
                uid = f"{source}:{row_ix}"
                row_ix += 1
                yield uid, text, meta


def count_chunks() -> int:
    return sum(1 for _ in iter_chunks())


def resolve_device(force_cpu: bool) -> str:
    import torch
    if force_cpu:
        return "cpu"
    if torch.cuda.is_available():
        return "cuda"
    if getattr(torch.backends, "mps", None) is not None and torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def batched(seq, size: int):
    buf = []
    for x in seq:
        buf.append(x)
        if len(buf) >= size:
            yield buf
            buf = []
    if buf:
        yield buf


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch-size", type=int, default=32,
                    help="embedding batch size")
    ap.add_argument("--chroma-batch", type=int, default=1024,
                    help="how many rows to send to Chroma per add() call")
    ap.add_argument("--force", action="store_true",
                    help="rebuild even when counts match")
    ap.add_argument("--force-cpu", action="store_true")
    args = ap.parse_args()

    # Lazy heavy imports — argparse errors should be fast.
    import chromadb
    import torch  # noqa: F401 (imported for side-effects + device probe)
    from sentence_transformers import SentenceTransformer
    from tqdm import tqdm

    log.info("counting chunks in %s ...", PROCESSED_DIR)
    expected = count_chunks()
    log.info("total chunks expected: %d", expected)
    if expected == 0:
        log.error("no chunked JSONL rows found — run clean_and_chunk.py first")
        return 1

    client = chromadb.PersistentClient(path=str(DB_DIR))
    existing_names = {c.name for c in client.list_collections()}

    if not args.force and COLLECTION_NAME in existing_names:
        col = client.get_collection(COLLECTION_NAME)
        current = col.count()
        if current == expected:
            log.info("collection '%s' already at %d/%d — skipping reindex",
                     COLLECTION_NAME, current, expected)
            return 0
        log.info("collection '%s' has %d rows, expected %d — resetting", COLLECTION_NAME, current, expected)
        client.delete_collection(COLLECTION_NAME)
    elif COLLECTION_NAME in existing_names:
        log.info("--force: dropping existing collection")
        client.delete_collection(COLLECTION_NAME)

    col = client.create_collection(
        name=COLLECTION_NAME,
        metadata={
            "hnsw:space": "cosine",
            "embedding_model": MODEL_NAME,
        },
    )

    device = resolve_device(args.force_cpu)
    log.info("loading embedding model %s on device=%s", MODEL_NAME, device)
    t_model = time.time()
    model = SentenceTransformer(MODEL_NAME, device=device)
    log.info("model loaded in %.1fs", time.time() - t_model)

    log.info("embedding %d chunks (batch=%d, chroma_batch=%d) ...",
             expected, args.batch_size, args.chroma_batch)

    t_start = time.time()
    written = 0
    id_buf: list[str] = []
    text_buf: list[str] = []
    meta_buf: list[dict] = []
    embed_buf: list[list[float]] = []

    def flush() -> None:
        nonlocal written, id_buf, text_buf, meta_buf, embed_buf
        if not id_buf:
            return
        col.add(ids=id_buf, embeddings=embed_buf, documents=text_buf, metadatas=meta_buf)
        written += len(id_buf)
        id_buf, text_buf, meta_buf, embed_buf = [], [], [], []

    with tqdm(total=expected, unit="chunk", dynamic_ncols=True) as bar:
        pending_ids: list[str] = []
        pending_texts: list[str] = []
        pending_metas: list[dict] = []

        for uid, text, meta in iter_chunks():
            pending_ids.append(uid)
            pending_texts.append("passage: " + text)
            pending_metas.append(meta)

            if len(pending_texts) >= args.batch_size:
                vecs = model.encode(
                    pending_texts,
                    batch_size=args.batch_size,
                    show_progress_bar=False,
                    normalize_embeddings=True,
                    convert_to_numpy=True,
                ).tolist()
                id_buf.extend(pending_ids)
                text_buf.extend(t[len("passage: "):] for t in pending_texts)
                meta_buf.extend(pending_metas)
                embed_buf.extend(vecs)
                bar.update(len(pending_ids))
                pending_ids, pending_texts, pending_metas = [], [], []

                if len(id_buf) >= args.chroma_batch:
                    flush()

        if pending_texts:
            vecs = model.encode(
                pending_texts,
                batch_size=args.batch_size,
                show_progress_bar=False,
                normalize_embeddings=True,
                convert_to_numpy=True,
            ).tolist()
            id_buf.extend(pending_ids)
            text_buf.extend(t[len("passage: "):] for t in pending_texts)
            meta_buf.extend(pending_metas)
            embed_buf.extend(vecs)
            bar.update(len(pending_ids))
        flush()

    dt = time.time() - t_start
    log.info("done: %d vectors indexed in %.1f min (%.1f chunks/s)",
             written, dt / 60, written / max(dt, 1e-6))
    log.info("collection '%s' now has %d rows in %s", COLLECTION_NAME, col.count(), DB_DIR)
    return 0


if __name__ == "__main__":
    sys.exit(main())
