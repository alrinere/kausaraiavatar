"""Non-invasive per-stage profiler for one /rag request.

Calls the retriever's internal methods directly with `time.perf_counter()`
around each stage so we see exactly where the wall time goes. No changes
to the production code path.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import chromadb  # noqa: E402
from sentence_transformers import SentenceTransformer  # noqa: E402

from hybrid_retriever import (  # noqa: E402
    HybridRetriever,
    load_bm25,
    tokenize,
    expand_tokens,
    extract_article_nums,
    detect_code_hint,
)
from urgency_classifier import classify_urgency, prompt_addendum  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DB_DIR = ROOT / "data" / "vectordb"
BM25_PATH = DB_DIR / "bm25.pkl"
MODEL_NAME = "intfloat/multilingual-e5-base"
COLLECTION_NAME = "kz_legal_rag"


def hr(label: str) -> None:
    print(f"\n{'─' * 76}\n{label}\n{'─' * 76}")


def timed(label: str, fn):
    t0 = time.perf_counter()
    out = fn()
    dt = (time.perf_counter() - t0) * 1000
    print(f"  {label:<48} {dt:>8.1f} ms")
    return out, dt


def main() -> int:
    question = " ".join(sys.argv[1:]) or "могут ли меня уволить во время больничного"

    hr("STARTUP (one-time; not counted in per-request budget)")
    _, t_client = timed("chromadb.PersistentClient",
                        lambda: chromadb.PersistentClient(path=str(DB_DIR)))
    client = chromadb.PersistentClient(path=str(DB_DIR))
    _, t_col = timed("get_collection",
                     lambda: client.get_collection(COLLECTION_NAME))
    col = client.get_collection(COLLECTION_NAME)
    _, t_bm25 = timed("load_bm25 (unpickle 56 MiB)",
                     lambda: load_bm25(BM25_PATH))
    bm25_pack = load_bm25(BM25_PATH)

    import torch
    device = "cpu"
    if torch.cuda.is_available():
        device = "cuda"
    elif getattr(torch.backends, "mps", None) is not None and torch.backends.mps.is_available():
        device = "mps"
    print(f"  device = {device}")
    _, t_embed_model = timed(f"SentenceTransformer({MODEL_NAME})",
                              lambda: SentenceTransformer(MODEL_NAME, device=device))
    model = SentenceTransformer(MODEL_NAME, device=device)

    def _embed(q: str):
        return model.encode("query: " + q,
                            normalize_embeddings=True,
                            convert_to_numpy=True).tolist()

    # Warm the embedder before the timed request so the first-call overhead
    # (weight upload to MPS, kernel compile, etc.) doesn't taint retrieval.
    _embed("warmup")

    _, t_rerank_load = timed("CrossEncoder(BAAI/bge-reranker-v2-m3) — first load",
                              lambda: __import__("sentence_transformers").CrossEncoder(
                                  "BAAI/bge-reranker-v2-m3", device=device, max_length=512))
    from sentence_transformers import CrossEncoder
    reranker = CrossEncoder("BAAI/bge-reranker-v2-m3", device=device, max_length=512)
    # Warm the reranker too
    reranker.predict([("warmup", "warmup document text " * 20)], show_progress_bar=False)

    retriever = HybridRetriever(col, bm25_pack, _embed, use_rerank=True, reranker=reranker)

    hr(f"REQUEST — {question!r}")
    print()

    total_start = time.perf_counter()

    _, t_classify = timed("urgency_classifier.classify_urgency()",
                          lambda: classify_urgency(question, "ru"))

    _, t_vec = timed("HybridRetriever._vector_topk (embed + Chroma query, k=20)",
                     lambda: retriever._vector_topk(question, 20, None))

    _, t_bm25_topk = timed("HybridRetriever._bm25_topk (tokenize + BM25 score, k=20)",
                           lambda: retriever._bm25_topk(question, 20, None))

    _, t_boost = timed("HybridRetriever._article_boost_ids",
                       lambda: retriever._article_boost_ids(question, None))

    # Full retrieve = vector + bm25 + fusion + reranker + assembly.
    # Run once with rerank ON, once with rerank OFF to isolate rerank cost.
    def _retrieve_full():
        return retriever.retrieve(question, top_k=5, lang=None)
    hits, t_full_with_rerank = timed("HybridRetriever.retrieve() TOTAL (rerank on, top_k=5)",
                                      _retrieve_full)

    retriever_no_rerank = HybridRetriever(col, bm25_pack, _embed, use_rerank=False)
    _, t_full_no_rerank = timed("HybridRetriever.retrieve() (rerank OFF, top_k=5)",
                                 lambda: retriever_no_rerank.retrieve(question, top_k=5, lang=None))

    # Reranker-only cost = pred over 20 (query, chunk) pairs
    docs = [h["document"] for h in hits]
    def _rerank_only():
        pairs = [(question, d) for d in docs]
        return reranker.predict(pairs, batch_size=32, show_progress_bar=False)
    _, t_rerank_only = timed("reranker.predict(20 pairs)  [isolated]",
                              _rerank_only)

    t_total = (time.perf_counter() - total_start) * 1000

    # Language reorder + format_chunk join (rag_server layer, cheap)
    def _format():
        chunks = [f"[{h['metadata'].get('law_name','')}, ст. {h['metadata'].get('article_num','')}]\n{h['document']}"
                  for h in hits]
        return "\n\n".join(chunks)
    _, t_format = timed("format_chunk + \\n\\n.join (rag_server layer)",
                        _format)

    hr("SUMMARY — per-request breakdown")
    print(f"  urgency classify                     {t_classify:>8.1f} ms")
    print(f"  vector top-20 (Chroma + embed)       {t_vec:>8.1f} ms")
    print(f"  BM25 top-20                          {t_bm25_topk:>8.1f} ms")
    print(f"  article-boost lookup                 {t_boost:>8.1f} ms")
    print(f"  cross-encoder rerank (20 pairs)      {t_rerank_only:>8.1f} ms")
    print(f"  format_chunk + join                  {t_format:>8.1f} ms")
    print(f"                                       {'-'*11}")
    print(f"  retrieve() TOTAL, rerank on          {t_full_with_rerank:>8.1f} ms")
    print(f"  retrieve() TOTAL, rerank off         {t_full_no_rerank:>8.1f} ms")
    print(f"  rerank overhead (on − off)           {t_full_with_rerank - t_full_no_rerank:>+8.1f} ms")
    print()
    print(f"  Test wall-clock (this script)        {t_total:>8.1f} ms")
    print()
    print("  Startup costs (paid once at server boot, NOT per request):")
    print(f"    load_bm25 pickle                   {t_bm25:>8.1f} ms")
    print(f"    embedding model                    {t_embed_model:>8.1f} ms")
    print(f"    cross-encoder model                {t_rerank_load:>8.1f} ms")
    return 0


if __name__ == "__main__":
    sys.exit(main())
