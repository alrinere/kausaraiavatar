"""Ask a legal question against the Kazakh legal RAG index.

    python3 scripts/ask.py "Могут ли меня уволить во время больничного?"
    python3 scripts/ask.py --lang kk "ИП тіркеу үшін не қажет?"
    python3 scripts/ask.py --top-k 8 "Какие документы нужны для апостилирования?"

The script embeds the question with `intfloat/multilingual-e5-large`
(prefix "query: "), retrieves the top-K most similar chunks from the
persistent ChromaDB collection built by `build_index.py`, prints them
with metadata for inspection, and — when `ANTHROPIC_API_KEY` is set —
sends a grounded prompt to Claude Sonnet for a final answer. Without an
API key it stops after retrieval, which is still useful for
sanity-checking what the retriever found.
"""

from __future__ import annotations

import argparse
import os
import sys
import textwrap
from pathlib import Path

# scripts/ is on the path when we `python3 scripts/ask.py …`; add explicitly
# so `import hybrid_retriever` also works when the script is imported.
sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent.parent
DB_DIR = ROOT / "data" / "vectordb"
BM25_PATH = DB_DIR / "bm25.pkl"

MODEL_NAME = "intfloat/multilingual-e5-base"
COLLECTION_NAME = "kz_legal_rag"

DEFAULT_LLM_MODEL = "claude-sonnet-4-6"
SYSTEM_PROMPT = (
    "Ты — юридический ассистент по законодательству Республики Казахстан. "
    "Отвечай точно, ссылаясь на конкретные статьи закона. "
    "Если информации недостаточно для ответа, скажи об этом честно."
)


def resolve_device(force_cpu: bool = False) -> str:
    import torch
    if force_cpu:
        return "cpu"
    if torch.cuda.is_available():
        return "cuda"
    if getattr(torch.backends, "mps", None) is not None and torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def format_chunk_for_context(idx: int, chunk: dict) -> str:
    meta = chunk["metadata"]
    header_bits = []
    ln = meta.get("law_name")
    an = meta.get("article_num")
    if ln:
        header_bits.append(str(ln))
    if an:
        header_bits.append(f"ст. {an}")
    source = meta.get("source", "?")
    url = meta.get("source_url", "")
    header = " · ".join(header_bits) if header_bits else "(без заголовка)"
    return f"[{idx}] {header}  (источник: {source}, {url})\n{chunk['document'].strip()}"


def print_retrieval(chunks: list[dict], score_kind: str = "RRF fused (vector+BM25)") -> None:
    print("\n" + "=" * 78)
    print(f"RETRIEVAL — top {len(chunks)} results ({score_kind})")
    print("=" * 78)
    for i, ch in enumerate(chunks, 1):
        meta = ch["metadata"]
        dist = ch.get("distance")
        bm25 = ch.get("bm25_score")
        fused = ch.get("fused_score", 0.0)
        boost = " [BOOSTED]" if ch.get("boosted") else ""
        signal_parts = [f"rrf={fused:.4f}"]
        if dist is not None:
            signal_parts.append(f"vec_dist={dist:.3f}")
        if bm25 is not None:
            signal_parts.append(f"bm25={bm25:.2f}")
        head = f"[{i}]{boost}  {'  '.join(signal_parts)}  lang={meta.get('lang','?')}  " \
               f"source={meta.get('source','?')}  {meta.get('law_name','')}  " \
               f"ст. {meta.get('article_num','')}"
        print(head)
        url = meta.get("source_url", "")
        if url:
            print(f"    url: {url}")
        body = ch["document"].strip()
        body = textwrap.fill(body, width=94, initial_indent="    ",
                             subsequent_indent="    ", max_lines=6, placeholder=" …")
        print(body)
        print()


def build_context_block(chunks: list[dict]) -> str:
    return "\n\n".join(format_chunk_for_context(i, c) for i, c in enumerate(chunks, 1))


def call_llm(question: str, chunks: list[dict], model_id: str, max_tokens: int) -> str | None:
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        return None
    try:
        import anthropic
    except ImportError:
        print("[warn] anthropic package not installed; run  pip install anthropic", file=sys.stderr)
        return None
    context = build_context_block(chunks)
    user_msg = (
        "Контекст (релевантные статьи закона):\n"
        f"{context}\n\n"
        f"Вопрос: {question}\n\n"
        "Ответ (со ссылками на конкретные статьи):"
    )
    client = anthropic.Anthropic(api_key=api_key)
    try:
        resp = client.messages.create(
            model=model_id,
            max_tokens=max_tokens,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_msg}],
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[error] LLM call failed: {exc}", file=sys.stderr)
        return None
    parts = []
    for block in resp.content:
        text = getattr(block, "text", None)
        if text:
            parts.append(text)
    return "\n".join(parts).strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("question", nargs="+", help="the question in RU or KK")
    ap.add_argument("--lang", choices=("ru", "kk", "all"), default="all",
                    help="restrict retrieval to a single language (default: all)")
    ap.add_argument("--top-k", type=int, default=5,
                    help="how many chunks to retrieve (default: 5)")
    ap.add_argument("--llm-model", default=DEFAULT_LLM_MODEL,
                    help="Anthropic model id (default: %(default)s)")
    ap.add_argument("--max-tokens", type=int, default=800)
    ap.add_argument("--force-cpu", action="store_true")
    ap.add_argument("--no-rerank", action="store_true",
                    help="disable cross-encoder reranker (A/B testing)")
    args = ap.parse_args()

    question = " ".join(args.question).strip()
    if not question:
        print("empty question", file=sys.stderr)
        return 2

    if not DB_DIR.exists():
        print(f"[error] vector db not found at {DB_DIR} — run build_index.py first",
              file=sys.stderr)
        return 1

    import chromadb
    from sentence_transformers import SentenceTransformer
    from hybrid_retriever import HybridRetriever, load_bm25

    client = chromadb.PersistentClient(path=str(DB_DIR))
    try:
        col = client.get_collection(COLLECTION_NAME)
    except Exception:  # noqa: BLE001
        print(f"[error] collection '{COLLECTION_NAME}' not found. Run build_index.py.",
              file=sys.stderr)
        return 1

    if not BM25_PATH.exists():
        print(f"[error] BM25 index not found at {BM25_PATH}. Run build_bm25.py.",
              file=sys.stderr)
        return 1

    device = resolve_device(args.force_cpu)
    print(f"[info] loading embedding model on {device} …", file=sys.stderr)
    model = SentenceTransformer(MODEL_NAME, device=device)
    print(f"[info] loading BM25 index …", file=sys.stderr)
    bm25_pack = load_bm25(BM25_PATH)

    def embed_query(q: str) -> list[float]:
        return model.encode(
            "query: " + q,
            normalize_embeddings=True,
            convert_to_numpy=True,
        ).tolist()

    retriever = HybridRetriever(col, bm25_pack, embed_query, use_rerank=not args.no_rerank)
    lang_arg = None if args.lang == "all" else args.lang
    chunks = retriever.retrieve(question, top_k=args.top_k, lang=lang_arg)

    print(f"\nВопрос: {question}")
    print(f"lang filter: {args.lang}   top_k: {args.top_k}")
    print_retrieval(chunks)

    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("=" * 78)
        print("ANTHROPIC_API_KEY not set — retrieval-only mode. Set the env var")
        print("to have the retrieved context grounded into a final answer.")
        print("=" * 78)
        return 0

    print("=" * 78)
    print(f"GENERATION — {args.llm_model}")
    print("=" * 78)
    answer = call_llm(question, chunks, args.llm_model, args.max_tokens)
    if answer is None:
        print("[LLM unavailable — see errors above]")
        return 1
    print(answer)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
