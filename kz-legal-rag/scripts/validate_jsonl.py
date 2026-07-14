"""Validate all processed JSONL files line-by-line and print a summary.

Checks per line:
  * parses as JSON
  * contains all required fields for the file's schema
  * lang value is one of the expected codes

Prints a report with:
  * record count per file
  * counts by language
  * counts by source (where applicable)
  * count of malformed / missing-field / bad-lang lines
"""

from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IN_DIR = ROOT / "data" / "processed"

# (required_fields, allowed_langs)
SCHEMAS: dict[str, tuple[list[str], set[str]]] = {
    "laws": (
        ["law_id", "law_name", "article_num", "chapter", "text", "lang",
         "date_effective", "source_url"],
        {"ru", "kk"},
    ),
    "qa_pairs": (
        ["question", "answer", "date", "topic_category", "lang", "source",
         "source_url"],
        {"ru", "kk"},
    ),
    "egov_services": (
        ["service_name", "category", "description", "required_docs", "steps",
         "requires_eds", "lang", "source_url"],
        {"ru", "kk"},
    ),
    "court_cases": (
        ["case_id", "court", "date", "category", "full_text",
         "outcome_summary", "source_url"],
        {"ru", "kk", None},  # court_cases schema doesn't declare a lang field
    ),
}


def validate_file(path: Path) -> dict:
    name = path.stem  # strip .jsonl
    base = name.removesuffix("_chunked")
    schema = SCHEMAS.get(base)
    if schema is None:
        return {"error": f"unknown schema for {path.name}"}
    required, allowed_langs = schema

    total = 0
    malformed = 0
    missing_field = 0
    bad_lang = 0
    by_lang: Counter[str] = Counter()
    by_source: Counter[str] = Counter()
    chunked_records = 0

    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            total += 1
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                malformed += 1
                continue
            for f in required:
                if f not in obj:
                    missing_field += 1
                    break
            lang = obj.get("lang")
            if lang not in allowed_langs:
                bad_lang += 1
            elif lang is not None:
                by_lang[lang] += 1
            src = obj.get("source") or obj.get("source_url", "")
            # For laws use law_id as source proxy; for egov use domain.
            if base == "laws":
                by_source[obj.get("law_id", "?")] += 1
            elif base == "qa_pairs":
                by_source[obj.get("source", "?")] += 1
            elif base == "egov_services":
                by_source["egov.kz"] += 1
            elif base == "court_cases":
                by_source["sud.gov.kz"] += 1
            if "chunk_index" in obj:
                chunked_records += 1

    return {
        "total": total,
        "malformed": malformed,
        "missing_field": missing_field,
        "bad_lang": bad_lang,
        "by_lang": dict(by_lang),
        "by_source_top": dict(by_source.most_common(10)),
        "chunked_records": chunked_records,
    }


def main() -> int:
    files = sorted(p for p in IN_DIR.glob("*.jsonl"))
    if not files:
        print(f"no jsonl files found in {IN_DIR}")
        return 0

    print(f"validation report — {IN_DIR}")
    print("=" * 72)
    grand_total = 0
    grand_by_lang: Counter[str] = Counter()
    for path in files:
        r = validate_file(path)
        print(f"\n{path.name}")
        print("-" * len(path.name))
        if "error" in r:
            print("  ERROR:", r["error"])
            continue
        print(f"  records:        {r['total']}")
        print(f"  malformed:      {r['malformed']}")
        print(f"  missing fields: {r['missing_field']}")
        print(f"  bad lang:       {r['bad_lang']}")
        print(f"  chunked rows:   {r['chunked_records']}")
        if r["by_lang"]:
            langs = ", ".join(f"{k}={v}" for k, v in sorted(r["by_lang"].items()))
            print(f"  by language:    {langs}")
        if r["by_source_top"]:
            srcs = ", ".join(f"{k}={v}" for k, v in r["by_source_top"].items())
            print(f"  by source:      {srcs}")
        grand_total += r["total"]
        for k, v in r["by_lang"].items():
            grand_by_lang[k] += v

    print("\n" + "=" * 72)
    print(f"GRAND TOTAL records:    {grand_total}")
    print(f"GRAND TOTAL by lang:    " + ", ".join(f"{k}={v}" for k, v in sorted(grand_by_lang.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
