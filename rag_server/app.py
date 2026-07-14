"""Flask RAG server bridging the avatar frontend to kz-legal-rag.

Endpoints (unchanged wire contract with the frontend):
  POST /rag     { question, n_results, lang? }  -> { context, chunks, citations, elapsed_ms }
  GET  /health

Under the hood: loads the persistent Chroma collection at
kz-legal-rag/data/vectordb and re-embeds each incoming question with
intfloat/multilingual-e5-base (with the required "query: " prefix), the
same model used to build the index. Returns concatenated top-K passages
plus per-chunk citation metadata so the frontend can name the source law.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

# Turn the cross-encoder reranker off with `RERANK=false python3 rag_server/app.py`.
# The reranker adds ~+10 Hit@1 and ~+11 Hit@5 (see kz-legal-rag/README.md § Eval),
# but it costs ~1.2 s per query warm on MPS and much more on CPU. Off = faster.
USE_RERANK = os.environ.get("RERANK", "true").strip().lower() not in ("0", "false", "no", "off")

import re
from flask import Flask, jsonify, request

# Kazakh-specific Cyrillic letters — presence of any of these in the
# query is a reliable signal the user wants a Kazakh answer, regardless
# of what language the UI happens to be set to.
_KK_LETTERS = re.compile(r"[әғқңөұүһі]", re.IGNORECASE)


def detect_question_lang(text: str) -> str:
    """Return 'kk' if the text carries Kazakh-specific letters, else 'ru'."""
    if _KK_LETTERS.search(text or ""):
        return "kk"
    return "ru"

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
KZ_RAG_ROOT = REPO_ROOT / "kz-legal-rag"
DB_DIR = KZ_RAG_ROOT / "data" / "vectordb"
BM25_PATH = DB_DIR / "bm25.pkl"

MODEL_NAME = "intfloat/multilingual-e5-base"
COLLECTION_NAME = "kz_legal_rag"

# Reuse the kz-legal-rag venv site-packages so we don't have to install a
# duplicate stack (chromadb, sentence-transformers, torch — hundreds of MB).
KZ_RAG_VENV = KZ_RAG_ROOT / ".venv"
for candidate in KZ_RAG_VENV.rglob("site-packages"):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))
    break

# The hybrid retriever lives beside the other RAG scripts.
sys.path.insert(0, str(KZ_RAG_ROOT / "scripts"))

import chromadb  # noqa: E402
from sentence_transformers import SentenceTransformer  # noqa: E402
import torch  # noqa: E402
from hybrid_retriever import HybridRetriever, load_bm25  # noqa: E402
from urgency_classifier import classify_urgency, prompt_addendum  # noqa: E402

app = Flask(__name__)
app.json.ensure_ascii = False

_client: chromadb.PersistentClient | None = None
_collection = None
_model: SentenceTransformer | None = None
_retriever: HybridRetriever | None = None


def resolve_device() -> str:
    if torch.cuda.is_available():
        return "cuda"
    if getattr(torch.backends, "mps", None) is not None and torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def init_rag() -> None:
    global _client, _collection, _model, _retriever
    if not DB_DIR.exists():
        raise RuntimeError(
            f"vector db not found at {DB_DIR}. "
            f"Run: cd {KZ_RAG_ROOT} && python3 scripts/build_index.py"
        )
    if not BM25_PATH.exists():
        raise RuntimeError(
            f"BM25 index not found at {BM25_PATH}. "
            f"Run: cd {KZ_RAG_ROOT} && python3 scripts/build_bm25.py"
        )
    _client = chromadb.PersistentClient(path=str(DB_DIR))
    _collection = _client.get_collection(COLLECTION_NAME)
    device = resolve_device()
    print(f"[rag] loading {MODEL_NAME} on {device} …", flush=True)
    _model = SentenceTransformer(MODEL_NAME, device=device)
    print(f"[rag] loading BM25 index …", flush=True)
    bm25_pack = load_bm25(BM25_PATH)

    def _embed(q: str) -> list[float]:
        return _model.encode(
            "query: " + q,
            normalize_embeddings=True,
            convert_to_numpy=True,
        ).tolist()

    _retriever = HybridRetriever(_collection, bm25_pack, _embed, use_rerank=USE_RERANK)
    print(
        f"[rag] ready — {_collection.count()} vectors + BM25 in {DB_DIR} "
        f"· reranker={'ON' if USE_RERANK else 'OFF'}",
        flush=True,
    )

    # Warm-up: eat the vector-cold-start (~5 s), the MPS reranker kernel
    # compile (~8 s), and the BM25 first-hit cost here so the user's first
    # message doesn't. Requests top-K larger than 1 so the reranker path
    # actually fires.
    print("[rag] warm-up …", flush=True)
    _warm_start = time.perf_counter()
    try:
        _retriever.retrieve("Могут ли меня уволить во время больничного", top_k=5)
        _retriever.retrieve("Еңбек кодексі бойынша демалыс күндері", top_k=5)
        print(f"[rag] warm-up done in {int((time.perf_counter() - _warm_start) * 1000)} ms", flush=True)
    except Exception as e:
        print(f"[rag] warm-up skipped: {e}", flush=True)


def format_chunk(doc: str, meta: dict) -> str:
    """Cite-friendly formatting so the LLM (and TTS) can name the source."""
    parts = []
    law_name = meta.get("law_name") or meta.get("source") or ""
    article = meta.get("article_num") or ""
    if law_name and article:
        parts.append(f"{law_name}, ст. {article}")
    elif law_name:
        parts.append(str(law_name))
    header = " · ".join(parts)
    body = doc.strip()
    return f"[{header}]\n{body}" if header else body


@app.route("/rag", methods=["POST"])
def rag():
    if _retriever is None:
        return jsonify({"context": "", "chunks": [], "error": "not initialized"}), 503

    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()
    n_results = int(data.get("n_results") or 5)
    lang = (data.get("lang") or "").strip().lower()

    if not question:
        return jsonify({"context": "", "chunks": [], "error": "empty question"}), 400

    n_results = max(1, min(n_results, 10))

    start = time.perf_counter()

    lang_filter = lang if lang in ("ru", "kk") else None
    # Classify BEFORE retrieval so we can log it alongside the hit list.
    question_lang = detect_question_lang(question)
    urgency = classify_urgency(question, question_lang)
    urgency_prompt = prompt_addendum(urgency["level"], question_lang)

    # Retrieve a larger pool so we can bias-reorder without losing cross-lang context.
    fetch_k = min(max(n_results * 2, 8), 20)
    hits = _retriever.retrieve(question, top_k=fetch_k, lang=lang_filter)

    # Same-language-first reordering. The question's own language is the
    # ground truth for answer language; we still keep cross-language hits
    # in the tail as auxiliary context (a KK query about Trudovoy Kodeks
    # can still benefit from the parallel RU article).
    same_lang = [h for h in hits if h["metadata"].get("lang") == question_lang]
    other_lang = [h for h in hits if h["metadata"].get("lang") != question_lang]
    hits = (same_lang + other_lang)[:n_results]

    formatted_chunks = [format_chunk(h["document"], h["metadata"]) for h in hits]
    context = "\n\n".join(formatted_chunks)
    elapsed_ms = int((time.perf_counter() - start) * 1000)

    citations = [
        {
            "law_name": h["metadata"].get("law_name", ""),
            "article_num": h["metadata"].get("article_num", ""),
            "lang": h["metadata"].get("lang", ""),
            "source": h["metadata"].get("source", ""),
            "source_url": h["metadata"].get("source_url", ""),
            "distance": h.get("distance"),
            "bm25_score": h.get("bm25_score"),
            "fused_score": h.get("fused_score"),
            "boosted": h.get("boosted", False),
        }
        for h in hits
    ]

    preview = question[:80].replace("\n", " ")
    label = f"[{urgency['level']}/{urgency['category']}]" if urgency["level"] != "normal" else "[normal]"
    print(f"\n❓ {label} {preview!r}", flush=True)
    print(f"📄 {len(formatted_chunks)} chunks · {elapsed_ms} ms · lang filter: {lang or 'all'}", flush=True)
    for i, c in enumerate(citations, 1):
        boost = " [BOOSTED]" if c.get("boosted") else ""
        d = c.get("distance")
        b = c.get("bm25_score")
        dbits = []
        if d is not None:
            dbits.append(f"vec={d:.3f}")
        if b is not None:
            dbits.append(f"bm25={b:.2f}")
        dstr = " ".join(dbits) if dbits else "(?)"
        print(f"  {i}.{boost} {c['law_name']} ст. {c['article_num']} ({c['lang']}, {dstr})", flush=True)

    return jsonify({
        "context": context,
        "chunks": formatted_chunks,
        "citations": citations,
        "elapsed_ms": elapsed_ms,
        "detected_lang": question_lang,
        "urgency": urgency,
        "prompt_addendum": urgency_prompt,
    })


@app.route("/health", methods=["GET"])
def health():
    if _collection is None:
        return jsonify({"status": "not_initialized"}), 503
    return jsonify({
        "status": "ok",
        "chunks_loaded": _collection.count(),
        "vectordb": str(DB_DIR),
        "embedding_model": MODEL_NAME,
    })


if __name__ == "__main__":
    init_rag()
    print("🚀 RAG server running on http://localhost:8000", flush=True)
    print("   POST /rag   {question, n_results, lang?}", flush=True)
    print("   GET  /health", flush=True)
    app.run(host="127.0.0.1", port=8000, debug=False)
