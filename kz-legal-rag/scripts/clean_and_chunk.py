"""Normalize whitespace and chunk long passages across the four JSONL files.

Reads: data/processed/{laws,qa_pairs,egov_services,court_cases}.jsonl
Writes: data/processed/{laws,qa_pairs,egov_services,court_cases}_chunked.jsonl

Each output line preserves ALL metadata fields from the source record and
adds:
  * chunk_index — 0-based position within the source record
  * chunk_total — how many chunks the source record was split into

Chunking targets ~400 tokens per chunk with 50-token overlap. Token
counting uses tiktoken (cl100k_base) when available, otherwise a
character-based approximation calibrated to Russian/Kazakh text.
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

ROOT = Path(__file__).resolve().parent.parent
IN_DIR = ROOT / "data" / "processed"
LOG_PATH = ROOT / "logs" / "clean_and_chunk.log"
LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.FileHandler(LOG_PATH, encoding="utf-8"), logging.StreamHandler()],
)
log = logging.getLogger("chunk")


def get_token_counter() -> Callable[[str], int]:
    try:
        import tiktoken  # type: ignore
        enc = tiktoken.get_encoding("cl100k_base")
        return lambda s: len(enc.encode(s, disallowed_special=()))
    except Exception as exc:  # noqa: BLE001
        log.warning("tiktoken unavailable (%s); falling back to char/3.2 heuristic", exc)
        return lambda s: max(1, int(len(s) / 3.2))


WHITESPACE_RE = re.compile(r"[ \t ]+")
MULTIBLANK_RE = re.compile(r"\n{3,}")


def normalize(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [WHITESPACE_RE.sub(" ", line).strip() for line in text.split("\n")]
    text = "\n".join(lines)
    text = MULTIBLANK_RE.sub("\n\n", text)
    return text.strip()


@dataclass
class ChunkSpec:
    target: int = 400
    overlap: int = 50
    hard_max: int = 500


def split_sentences(text: str) -> list[str]:
    """Very lightweight sentence splitter for RU/KK/mixed text."""
    parts = re.split(r"(?<=[.!?…])\s+", text)
    return [p.strip() for p in parts if p.strip()]


def make_chunks(text: str, count_tokens: Callable[[str], int], spec: ChunkSpec) -> list[str]:
    """Yield ~target-token chunks with ~overlap-token overlap.

    Sentences are the atomic unit; if a single sentence exceeds hard_max
    it is split by whitespace to fit.
    """
    if not text.strip():
        return []
    total = count_tokens(text)
    if total <= spec.hard_max:
        return [text]

    sentences = split_sentences(text)
    if not sentences:
        return [text]

    chunks: list[str] = []
    buf: list[str] = []
    buf_tokens = 0

    def flush() -> None:
        nonlocal buf, buf_tokens
        if buf:
            chunks.append(" ".join(buf).strip())
            # Build overlap from tail of buf
            if spec.overlap > 0:
                tail: list[str] = []
                tail_tokens = 0
                for s in reversed(buf):
                    st = count_tokens(s)
                    if tail_tokens + st > spec.overlap:
                        break
                    tail.insert(0, s)
                    tail_tokens += st
                buf = tail
                buf_tokens = tail_tokens
            else:
                buf = []
                buf_tokens = 0

    for sent in sentences:
        st = count_tokens(sent)
        if st > spec.hard_max:
            # split by whitespace into fitting slices
            words = sent.split()
            slice_buf: list[str] = []
            slice_tokens = 0
            for w in words:
                wt = count_tokens(w + " ")
                if slice_tokens + wt > spec.hard_max and slice_buf:
                    chunks.append(" ".join(slice_buf).strip())
                    slice_buf = []
                    slice_tokens = 0
                slice_buf.append(w)
                slice_tokens += wt
            if slice_buf:
                buf.append(" ".join(slice_buf))
                buf_tokens += slice_tokens
            continue

        if buf_tokens + st > spec.target and buf:
            flush()
        buf.append(sent)
        buf_tokens += st

    if buf:
        chunks.append(" ".join(buf).strip())
    return [c for c in chunks if c]


# Which field(s) in each file hold the chunkable passage.
# For egov we join structured fields into one passage so chunks carry
# the whole service description end-to-end.
CHUNK_FIELDS: dict[str, list[str]] = {
    "laws": ["text"],
    "qa_pairs": ["answer"],
    "egov_services": ["service_name", "description", "steps", "required_docs",
                      "cost", "term"],
    "court_cases": ["full_text"],
}


def _stringify(v) -> str:
    if isinstance(v, list):
        return "\n".join(str(x) for x in v if x)
    if v is None:
        return ""
    return str(v)


def stream_jsonl(path: Path) -> Iterable[dict]:
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError as exc:
                log.warning("skip malformed line in %s: %s", path.name, exc)


def process(name: str, count_tokens: Callable[[str], int], spec: ChunkSpec) -> tuple[int, int]:
    src = IN_DIR / f"{name}.jsonl"
    dst = IN_DIR / f"{name}_chunked.jsonl"
    if not src.exists():
        log.warning("skip %s (no input file)", src.name)
        return (0, 0)
    fields = CHUNK_FIELDS[name]
    in_count = 0
    out_count = 0
    with dst.open("w", encoding="utf-8") as out:
        for rec in stream_jsonl(src):
            in_count += 1
            # Normalize every string field in place.
            for k, v in list(rec.items()):
                if isinstance(v, str):
                    rec[k] = normalize(v)
                elif isinstance(v, list):
                    rec[k] = [normalize(x) if isinstance(x, str) else x for x in v]
            passage = "\n".join(_stringify(rec.get(f)) for f in fields).strip()
            chunks = make_chunks(passage, count_tokens, spec)
            if not chunks:
                continue
            for i, ch in enumerate(chunks):
                sub = dict(rec)
                sub["chunk_text"] = ch
                sub["chunk_index"] = i
                sub["chunk_total"] = len(chunks)
                out.write(json.dumps(sub, ensure_ascii=False) + "\n")
                out_count += 1
    log.info("%-16s in=%d chunks=%d", name, in_count, out_count)
    return (in_count, out_count)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=int, default=400)
    ap.add_argument("--overlap", type=int, default=50)
    ap.add_argument("--hard-max", type=int, default=500)
    args = ap.parse_args()

    spec = ChunkSpec(target=args.target, overlap=args.overlap, hard_max=args.hard_max)
    count_tokens = get_token_counter()

    grand_in = 0
    grand_out = 0
    for name in ("laws", "qa_pairs", "egov_services", "court_cases"):
        cin, cout = process(name, count_tokens, spec)
        grand_in += cin
        grand_out += cout
    log.info("TOTAL in=%d chunks=%d", grand_in, grand_out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
