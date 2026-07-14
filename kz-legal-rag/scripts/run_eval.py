"""Evaluate HybridRetriever against data/eval/eval_set.jsonl.

Metrics per run:
  * Hit@1  — expected article in position 1
  * Hit@5  — expected article anywhere in top-5
  * MRR    — mean reciprocal rank of the expected article across all queries
  * lang_match — fraction of queries where the majority language of top-5
    matches the question's language

Per-question details are written to data/eval/results_{tag}_{ts}.jsonl.
The 10 worst-performing questions (expected not in top-5) are printed at
the end for manual inspection.

Usage:
    python3 scripts/run_eval.py                     # default (with reranker if built)
    python3 scripts/run_eval.py --no-rerank         # disable reranker for A/B
    python3 scripts/run_eval.py --tag baseline
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path
from statistics import mean

# scripts/ on path
sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent.parent
DB_DIR = ROOT / "data" / "vectordb"
BM25_PATH = DB_DIR / "bm25.pkl"
EVAL_PATH = ROOT / "data" / "eval" / "eval_set.jsonl"
RESULTS_DIR = ROOT / "data" / "eval"

MODEL_NAME = "intfloat/multilingual-e5-base"
COLLECTION_NAME = "kz_legal_rag"


def load_eval_set() -> list[dict]:
    items: list[dict] = []
    with EVAL_PATH.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            items.append(json.loads(line))
    return items


def chunk_matches_law(citation: dict, expected_law_id: str, expected_article: str) -> bool:
    return (
        citation.get("metadata", {}).get("source") == "laws"
        and citation.get("metadata", {}).get("law_id") == expected_law_id
        and str(citation.get("metadata", {}).get("article_num", "")) == str(expected_article)
    )


def chunk_matches_egov(citation: dict, expected_url: str) -> bool:
    return (
        citation.get("metadata", {}).get("source") == "egov_services"
        and citation.get("metadata", {}).get("source_url") == expected_url
    )


def rank_of_expected(hits: list[dict], item: dict) -> int | None:
    """Return 1-based rank of the first correct hit, or None."""
    if item.get("expected_source") == "egov_services":
        exp_url = item.get("expected_service_url", "")
        for i, h in enumerate(hits, 1):
            if chunk_matches_egov(h, exp_url):
                return i
        return None
    exp_law = item.get("expected_law_id", "")
    exp_art = str(item.get("expected_article_num", ""))
    for i, h in enumerate(hits, 1):
        if chunk_matches_law(h, exp_law, exp_art):
            return i
    return None


def majority_lang(hits: list[dict]) -> str:
    langs = [h.get("metadata", {}).get("lang", "") for h in hits]
    if not langs:
        return ""
    return Counter(langs).most_common(1)[0][0]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="run", help="tag for output filename")
    ap.add_argument("--top-k", type=int, default=5)
    ap.add_argument("--no-rerank", action="store_true",
                    help="disable cross-encoder reranker if enabled")
    ap.add_argument("--force-cpu", action="store_true")
    args = ap.parse_args()

    if not EVAL_PATH.exists():
        print(f"[error] eval set not found at {EVAL_PATH}", file=sys.stderr)
        return 1

    import chromadb
    from sentence_transformers import SentenceTransformer
    from hybrid_retriever import HybridRetriever, load_bm25

    print("[eval] loading Chroma + BM25 + embedding model …", file=sys.stderr)
    client = chromadb.PersistentClient(path=str(DB_DIR))
    col = client.get_collection(COLLECTION_NAME)
    bm25_pack = load_bm25(BM25_PATH)

    import torch
    if args.force_cpu:
        device = "cpu"
    elif torch.cuda.is_available():
        device = "cuda"
    elif getattr(torch.backends, "mps", None) is not None and torch.backends.mps.is_available():
        device = "mps"
    else:
        device = "cpu"

    model = SentenceTransformer(MODEL_NAME, device=device)
    def embed_query(q: str) -> list[float]:
        return model.encode(
            "query: " + q,
            normalize_embeddings=True,
            convert_to_numpy=True,
        ).tolist()

    retriever_kwargs: dict = {}
    # Passed through only if the retriever supports it (added in step 3)
    if args.no_rerank:
        retriever_kwargs["use_rerank"] = False

    try:
        retriever = HybridRetriever(col, bm25_pack, embed_query, **retriever_kwargs)
    except TypeError:
        # older signature — no reranker support yet
        retriever = HybridRetriever(col, bm25_pack, embed_query)

    items = load_eval_set()
    print(f"[eval] running {len(items)} queries with top_k={args.top_k} …", file=sys.stderr)

    results: list[dict] = []
    t0 = time.perf_counter()
    for item in items:
        hits = retriever.retrieve(item["question"], top_k=args.top_k, lang=None)
        rank = rank_of_expected(hits, item)
        maj = majority_lang(hits)
        results.append({
            "id": item["id"],
            "question": item["question"],
            "question_lang": item["question_lang"],
            "category": item["category"],
            "expected": (
                f"{item.get('expected_law_id','')}::art {item.get('expected_article_num','')}"
                if item.get("expected_law_id")
                else f"egov::{item.get('expected_service_url','')}"
            ),
            "rank": rank,
            "top5_langs": [h["metadata"].get("lang", "") for h in hits],
            "majority_lang": maj,
            "lang_match": maj == item["question_lang"],
            "top5_citations": [
                f"{h['metadata'].get('law_name','')} ст.{h['metadata'].get('article_num','') or '-'} ({h['metadata'].get('lang','')})"
                for h in hits
            ],
        })
    dt = time.perf_counter() - t0

    n = len(results)
    hit1 = sum(1 for r in results if r["rank"] == 1) / n
    hit5 = sum(1 for r in results if r["rank"] is not None) / n
    mrr = mean(1.0 / r["rank"] if r["rank"] else 0.0 for r in results)
    lang_match = sum(1 for r in results if r["lang_match"]) / n

    # per-category breakdown
    by_cat: dict[str, list[dict]] = {}
    for r in results:
        by_cat.setdefault(r["category"], []).append(r)

    ts = time.strftime("%Y%m%d_%H%M%S")
    out_path = RESULTS_DIR / f"results_{args.tag}_{ts}.jsonl"
    with out_path.open("w", encoding="utf-8") as fh:
        for r in results:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")

    # ---- Report ----
    print()
    print("=" * 68)
    print(f"EVAL — tag={args.tag}  n={n}  top_k={args.top_k}  elapsed={dt:.1f}s")
    print("=" * 68)
    print(f"  Hit@1            {hit1*100:5.1f}%")
    print(f"  Hit@5            {hit5*100:5.1f}%")
    print(f"  MRR              {mrr:.4f}")
    print(f"  lang_match@5     {lang_match*100:5.1f}%")
    print()
    print(f"  By category (Hit@5):")
    for cat, rs in sorted(by_cat.items()):
        h5 = sum(1 for r in rs if r["rank"] is not None) / len(rs)
        print(f"    {cat:>10}  {h5*100:5.1f}%  ({sum(1 for r in rs if r['rank'] is not None)}/{len(rs)})")

    misses = [r for r in results if r["rank"] is None]
    print()
    print(f"  Miss@5: {len(misses)} questions where expected article not in top-5")
    if misses:
        print("  Worst 10:")
        for r in misses[:10]:
            print(f"    [{r['id']}] ({r['question_lang']}) {r['question'][:60]!r}")
            print(f"       expected: {r['expected']}")
            print(f"       top-5:    {r['top5_citations'][:5]}")
    print()
    print(f"  Details → {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
