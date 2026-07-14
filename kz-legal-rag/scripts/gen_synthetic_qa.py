"""Generate synthetic QA pairs from laws.jsonl.

Two modes:

  * `--mode templates` (default) — deterministic, offline. Uses
    HIGH-PRECISION cue patterns to decide which category-specific
    template (if any) fits an article, plus a category-neutral catchall
    that is always safe. Every subject is quoted («…») so the template
    survives any Russian/Kazakh noun case.

  * `--mode llm` — calls Claude Haiku 4.5 to write natural-sounding
    questions grounded in the article. Requires `ANTHROPIC_API_KEY`.

Guards:

  1. Repealed articles are detected via canonical repeal markers
     ("исключен(?:а|о) Законом", "утратил(а|о)? силу", "алып тасталды")
     inside the first ~600 characters. No QA is generated for these.
     If `--annotate-laws-status` is passed, laws.jsonl is rewritten
     with a `"status": "repealed" | "active"` field on every record.

  2. Category templates are only applied when strong evidence exists in
     the article body — e.g. deadlines require an explicit "в течение N
     дн(ей|я)" / "не позднее" / "N-күн ішінде" pattern, not any mention
     of the word "срок" (which occurs in every Criminal Code punishment
     line and every shelf-life definition).

Every synthetic record carries `"source": "synthetic"` and
`"is_synthetic": true`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import random
import re
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parent.parent
LAWS_PATH = ROOT / "data" / "processed" / "laws.jsonl"
OUT_PATH = ROOT / "data" / "processed" / "qa_pairs.jsonl"
LOG_PATH = ROOT / "logs" / "gen_synthetic_qa.log"
LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.FileHandler(LOG_PATH, encoding="utf-8"), logging.StreamHandler()],
)
log = logging.getLogger("synth")


# ----- Repeal detection ---------------------------------------------------

REPEAL_HEAD_CHARS = 600  # scan only the top of the article

REPEAL_PATTERNS_RU = [
    re.compile(r"\bисключен[аоы]?\s+Законом\b"),
    re.compile(r"\bутратил[аи]?\s+силу\b"),
    re.compile(r"^\s*Сноска\.\s*Стать[яю]\s+[\d-]+\s*исключен", re.MULTILINE),
]
REPEAL_PATTERNS_KK = [
    re.compile(r"\bалып\s+тасталды\b"),
    re.compile(r"\bкүшін\s+жойды\b"),
]


def is_repealed(text: str, lang: str) -> bool:
    head = text[:REPEAL_HEAD_CHARS]
    patterns = REPEAL_PATTERNS_RU if lang == "ru" else REPEAL_PATTERNS_KK
    return any(p.search(head) for p in patterns)


# ----- Category detection (strict) ---------------------------------------

# Each category requires at least one pattern hit. Patterns are chosen so
# they only fire on strong, unambiguous evidence — not on any occurrence
# of a topical word.

CAT_PATTERNS_RU: dict[str, list[re.Pattern]] = {
    "penalty": [
        re.compile(r"\bнаказыва(?:ется|ются|лся|лись)\b", re.I),
        re.compile(r"\bлишени[еям]+\s+свободы\s+на\s+срок\b", re.I),
        re.compile(r"\bштрафа?\s+в\s+размере\b", re.I),
        re.compile(r"\bисправительны[хм]\s+работ", re.I),
        re.compile(r"\bконфискаци[яией]", re.I),
        re.compile(r"\bобщественны[хм]\s+работ", re.I),
        re.compile(r"\bадминистративн(?:ый|ое)\s+(?:арест|штраф|выдворение)", re.I),
    ],
    "deadline": [
        # explicit numeric-time-unit patterns; excludes "срок ... лишения свободы"
        re.compile(r"в\s+течение\s+(?:\d+|одного|двух|трех|четырех|пяти|шести|семи|восьми|девяти|десяти)\s+(?:рабочих\s+|календарных\s+)?(?:дн(?:ей|я)|недель|месяц(?:ев|а)?|лет|года|часов)", re.I),
        re.compile(r"не\s+позднее\s+(?:\d+|одного|двух|трех|пяти|десяти)\s+(?:рабочих\s+|календарных\s+)?(?:дн(?:ей|я)|недель|месяц|лет)", re.I),
        re.compile(r"срок\s+(?:рассмотрения|подачи|исполнения|оказания|обжалования|давности|принятия|обращения|представления)", re.I),
        re.compile(r"срок\s+(?:составляет|не\s+превышает|устанавливается|исчисляется)", re.I),
    ],
    "documents": [
        re.compile(r"перечень\s+(?:необходимых\s+)?документов", re.I),
        re.compile(r"прилага(?:ются|ется)\s+следующие\s+документ", re.I),
        re.compile(r"к\s+заявлению\s+прилага(?:ются|ется)", re.I),
        re.compile(r"представля(?:ются|ет|ются)\s+следующие\s+документ", re.I),
        re.compile(r"необходимо\s+представить\s+следующие\s+документ", re.I),
    ],
    "procedure": [
        # title-line signal only, to avoid over-triggering
        re.compile(r"^\s*(?:Порядок|Правила|Процедура)\b", re.MULTILINE),
    ],
}
CAT_PATTERNS_KK: dict[str, list[re.Pattern]] = {
    "penalty": [
        re.compile(r"\bжазаланады\b", re.I),
        re.compile(r"\bбас\s+бостандығынан\s+айыр", re.I),
        re.compile(r"\bайыппұл\s+салу\b", re.I),
        re.compile(r"\bтүзеу\s+жұмыстар", re.I),
        re.compile(r"\bқоғамдық\s+жұмыстар", re.I),
        re.compile(r"\bтәркілеу\b", re.I),
    ],
    "deadline": [
        re.compile(r"(?:\d+|бір|екі|үш|төрт|бес|алты|жеті|сегіз|тоғыз|он)\s+(?:жұмыс\s+|күнтізбелік\s+)?күн(?:\s+|-|нің)?ішінде", re.I),
        re.compile(r"(?:\d+|бір|екі|үш|бес|он)\s+(?:жұмыс\s+|күнтізбелік\s+)?күн(?:нен)?\s+кешіктірмей", re.I),
        re.compile(r"мерзім(?:і|дері)?\s+(?:белгілене|бекітіле|асп[аайы]|құра[йы])", re.I),
    ],
    "documents": [
        re.compile(r"құжаттар(?:дың)?\s+тізбесі", re.I),
        re.compile(r"мына\s+құжаттар\s+(?:қоса\s+берілед|ұсыныл)", re.I),
        re.compile(r"өтінішке\s+мына\s+құжаттар", re.I),
    ],
    "procedure": [
        re.compile(r"^\s*.{0,120}(?:тәртіб|қағидалар|рәсімі)\s*$", re.MULTILINE | re.I),
    ],
}


def detect_categories(text: str, lang: str) -> list[str]:
    patterns = CAT_PATTERNS_RU if lang == "ru" else CAT_PATTERNS_KK
    return [cat for cat, ps in patterns.items() if any(p.search(text) for p in ps)]


# ----- Templates (subject-safe: all subjects in «…») ---------------------

TEMPLATES_RU = {
    "penalty": [
        "Какое наказание предусмотрено статьёй {article_num} {law_name}?",
        "Что грозит по статье {article_num} {law_name} за «{subject}»?",
    ],
    "deadline": [
        "Какой срок установлен статьёй {article_num} {law_name}?",
        "Какие сроки предусмотрены статьёй {article_num} {law_name} по вопросу «{subject}»?",
    ],
    "documents": [
        "Какие документы требует статья {article_num} {law_name}?",
        "Какой перечень документов установлен статьёй {article_num} {law_name}?",
    ],
    "procedure": [
        "Какой порядок предусмотрен статьёй {article_num} {law_name}?",
        "Как регулируется процедура «{subject}» согласно статье {article_num} {law_name}?",
    ],
    "catchall": [
        "О чём статья {article_num} {law_name}?",
        "Что регулирует статья {article_num} {law_name} — «{subject}»?",
        "Что установлено статьёй {article_num} {law_name} по вопросу «{subject}»?",
    ],
}
TEMPLATES_KK = {
    "penalty": [
        "{law_name} {article_num}-бабы қандай жауаптылық белгілейді?",
        "{law_name} {article_num}-бабы бойынша «{subject}» үшін қандай жаза көзделген?",
    ],
    "deadline": [
        "{law_name} {article_num}-бабы қандай мерзімдерді белгілейді?",
        "«{subject}» бойынша {law_name} {article_num}-бабы қандай мерзім белгілейді?",
    ],
    "documents": [
        "{law_name} {article_num}-бабы қандай құжаттарды талап етеді?",
        "«{subject}» үшін қандай құжаттар қажет — {law_name} {article_num}-бабы бойынша?",
    ],
    "procedure": [
        "{law_name} {article_num}-бабы қандай тәртіпті белгілейді?",
        "«{subject}» тәртібі {law_name} {article_num}-бабында қалай реттелген?",
    ],
    "catchall": [
        "{law_name} {article_num}-бабы нені реттейді?",
        "{law_name} {article_num}-бабында не туралы айтылған?",
        "«{subject}» — {law_name} {article_num}-бабы бойынша нені білдіреді?",
    ],
}


# ----- Helpers -----------------------------------------------------------

def article_subject(text: str) -> str:
    """First sentence-ish fragment of the article (used only inside quotes)."""
    first_line = text.strip().split("\n", 1)[0].strip()
    if len(first_line) > 120:
        first_line = first_line[:120].rsplit(" ", 1)[0]
    return first_line.rstrip(".:;–—")


def render_answer(text: str, max_chars: int = 800) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= max_chars:
        return text
    cut = text[:max_chars]
    return cut.rsplit(" ", 1)[0].rstrip(",;") + "…"


def render_question(cat: str, lang: str, subject: str, article_num: str, law_name: str, rng: random.Random) -> str:
    bank = TEMPLATES_RU if lang == "ru" else TEMPLATES_KK
    template = rng.choice(bank[cat])
    return template.format(subject=subject, article_num=article_num, law_name=law_name)


# ----- LLM mode (unchanged from prior version, kept for optional use) ----

def llm_generate(text: str, lang: str, article_num: str, law_name: str, max_pairs: int) -> list[dict] | None:
    try:
        import anthropic  # type: ignore
    except ImportError:
        log.error("anthropic package not installed; run  pip install anthropic")
        return None
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        log.error("ANTHROPIC_API_KEY not set; cannot use --mode llm")
        return None
    client = anthropic.Anthropic(api_key=api_key)
    lang_label = "Russian" if lang == "ru" else "Kazakh"
    prompt = (
        f"You are drafting SYNTHETIC training questions for a legal RAG assistant. "
        f"Given one article from a Kazakh legal code, write {max_pairs} concise, "
        f"natural {lang_label} questions that a citizen might realistically ask, "
        f"whose answer would be found in the article. Prefer questions like "
        f"\"Что грозит за …?\", \"Какие документы нужны для …?\", \"В какие сроки …?\", "
        f"\"Каков порядок …?\", \"Что такое …?\". Return JSON only: "
        f'{{"questions":["…","…"]}}. Do not include the answer.\n\n'
        f"Law: {law_name}\nArticle: {article_num}\n\n{text[:2400]}"
    )
    try:
        resp = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=400,
            messages=[{"role": "user", "content": prompt}],
        )
    except Exception as exc:  # noqa: BLE001
        log.warning("LLM call failed for %s art %s: %s", law_name, article_num, exc)
        return None
    raw = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
    m = re.search(r"\{.*\}", raw, re.DOTALL)
    if not m:
        return None
    try:
        payload = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
    return [{"question": q, "answer": render_answer(text)} for q in payload.get("questions", []) if q.strip()]


# ----- IO helpers --------------------------------------------------------

def iter_articles() -> Iterable[dict]:
    with LAWS_PATH.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def purge_synthetic_from_qa_pairs() -> int:
    """Drop existing synthetic rows so we can regenerate cleanly."""
    if not OUT_PATH.exists():
        return 0
    kept: list[dict] = []
    dropped = 0
    with OUT_PATH.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if obj.get("source") == "synthetic" or obj.get("is_synthetic"):
                dropped += 1
                continue
            kept.append(obj)
    with OUT_PATH.open("w", encoding="utf-8") as fh:
        for obj in kept:
            fh.write(json.dumps(obj, ensure_ascii=False) + "\n")
    return dropped


def annotate_laws_status() -> tuple[int, int]:
    """Add `status: 'active' | 'repealed'` to every record in laws.jsonl."""
    if not LAWS_PATH.exists():
        return (0, 0)
    active = 0
    repealed = 0
    lines: list[str] = []
    with LAWS_PATH.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            status = "repealed" if is_repealed(obj.get("text", ""), obj.get("lang", "ru")) else "active"
            obj["status"] = status
            if status == "active":
                active += 1
            else:
                repealed += 1
            lines.append(json.dumps(obj, ensure_ascii=False))
    with LAWS_PATH.open("w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    return (active, repealed)


# ----- Driver ------------------------------------------------------------

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["templates", "llm"], default="templates")
    ap.add_argument("--per-article", type=int, default=2,
                    help="max QA pairs per source article (1 catchall + up to 1 category)")
    ap.add_argument("--limit-articles", type=int, default=0)
    ap.add_argument("--llm-delay", type=float, default=0.4)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--purge-existing", action="store_true", default=True,
                    help="drop pre-existing synthetic rows before regenerating (default: on)")
    ap.add_argument("--no-purge-existing", dest="purge_existing", action="store_false")
    ap.add_argument("--annotate-laws-status", action="store_true", default=True,
                    help="rewrite laws.jsonl with status: active|repealed (default: on)")
    ap.add_argument("--no-annotate-laws-status", dest="annotate_laws_status", action="store_false")
    args = ap.parse_args()

    rng = random.Random(args.seed)

    if args.annotate_laws_status:
        active, repealed = annotate_laws_status()
        log.info("laws.jsonl annotated: %d active, %d repealed", active, repealed)

    if args.purge_existing:
        dropped = purge_synthetic_from_qa_pairs()
        log.info("purged %d existing synthetic rows from qa_pairs.jsonl", dropped)

    n_articles = 0
    n_repealed = 0
    n_written = 0
    cat_counts: Counter[str] = Counter()

    with OUT_PATH.open("a", encoding="utf-8") as out:
        for rec in iter_articles():
            n_articles += 1
            if args.limit_articles and n_articles > args.limit_articles:
                break
            text = rec.get("text", "")
            lang = rec.get("lang")
            if not text or lang not in ("ru", "kk"):
                continue
            if is_repealed(text, lang):
                n_repealed += 1
                continue

            subject = article_subject(text)
            article_num = str(rec.get("article_num", ""))
            law_name = rec.get("law_name", "")

            pairs: list[dict] = []

            if args.mode == "llm":
                llm = llm_generate(text, lang, article_num, law_name, args.per_article)
                if llm:
                    pairs = llm
                time.sleep(args.llm_delay)

            if not pairs:
                # Always emit a catchall question.
                pairs.append({
                    "question": render_question("catchall", lang, subject, article_num, law_name, rng),
                    "answer": render_answer(text),
                    "template_category": "catchall",
                })
                cat_counts["catchall"] += 1
                # If a strict category matches, add one specialized question.
                if args.per_article >= 2:
                    cats = detect_categories(text, lang)
                    if cats:
                        cat = cats[0]
                        pairs.append({
                            "question": render_question(cat, lang, subject, article_num, law_name, rng),
                            "answer": render_answer(text),
                            "template_category": cat,
                        })
                        cat_counts[cat] += 1

            for p in pairs:
                out_rec = {
                    "question": p["question"],
                    "answer": p["answer"],
                    "date": None,
                    "topic_category": p.get("template_category"),
                    "lang": lang,
                    "source": "synthetic",
                    "is_synthetic": True,
                    "generation_mode": args.mode,
                    "source_url": rec.get("source_url", ""),
                    "source_law_id": rec.get("law_id"),
                    "source_article_num": article_num,
                }
                out.write(json.dumps(out_rec, ensure_ascii=False) + "\n")
                n_written += 1

            if n_articles % 1000 == 0:
                log.info("progress: %d articles, %d skipped repealed, %d written",
                         n_articles, n_repealed, n_written)

    log.info("done: %d articles, %d skipped repealed, %d QA written",
             n_articles, n_repealed, n_written)
    log.info("per-category counts: %s", dict(cat_counts))
    return 0


if __name__ == "__main__":
    sys.exit(main())
