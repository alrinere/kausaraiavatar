# kz-legal-rag

Kazakh + Russian legal RAG dataset **and** the retrieval pipeline that plugs
it into the ISSAI-avatar frontend in the parent repo. The dataset is
scraped from four public Republic of Kazakhstan legal sources; the
retrieval stack is a hybrid (dense + BM25) index with a cross-encoder
reranker, an urgency classifier, and a Flask server that bridges the
whole thing to the React/Three.js avatar site so a user can speak a
legal question and hear back a grounded answer with a specific article
citation.

## Architecture at a glance

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  ISSAI Avatar (React + R3F, port 5173)                                      │
│    src/hooks/useChat.jsx                                                    │
│       ├─ POST /rag  ────────────────────────────► rag_server (port 8000)    │
│       │                                             │                       │
│       │ ◄──── {context, citations, urgency,        │                       │
│       │        prompt_addendum, detected_lang}     ▼                       │
│       │                                    HybridRetriever                 │
│       │                                    ├─ vector (e5-base + Chroma)    │
│       │                                    ├─ BM25 (rank-bm25 pickle)      │
│       │                                    ├─ RRF fusion (k=60)            │
│       │                                    ├─ article-number boost         │
│       │                                    ├─ synonym expansion (RU/KK)    │
│       │                                    └─ cross-encoder rerank         │
│       │                                       (BAAI/bge-reranker-v2-m3)    │
│       │                                                                     │
│       └─ POST Groq (Llama 3.3 70B) — grounded answer                        │
│              └─ POST MangiSoz TTS → audio → avatar speaks + lipsync          │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Quick start — running the avatar site with legal RAG

**Terminal 1 — RAG server** (Python; leave open):

```bash
cd /Users/makbuk/Downloads/small_llm_avatar-main
source kz-legal-rag/.venv/bin/activate
python3 rag_server/app.py
```

Wait for `🚀 RAG server running on http://localhost:8000` (~30–90 s on
first boot; loads the e5-base + bge-reranker weights).

**Terminal 2 — Vite dev server** (React frontend):

```bash
cd /Users/makbuk/Downloads/small_llm_avatar-main
npm run dev
```

Open **http://localhost:5173/** → pick language → **Start Conversation**
→ ask a legal question (voice or text).

## Directory layout

```
kz-legal-rag/
  data/
    raw/               cached HTML / JSON per source
      adilet/          codes and laws HTML (per law_id, per lang)
      zqai/            /api/news JSON snapshots
      egov/            service pages + sitemap
      sud_gov_kz/      blocked-request HTML (documented, not usable)
    processed/
      laws.jsonl                 — one line per article, RU + KK
      laws_chunked.jsonl         — chunked to ~400 tokens
      qa_pairs.jsonl             — Q/A pairs (9 real + 11 753 synthetic)
      qa_pairs_chunked.jsonl
      egov_services.jsonl        — government services
      egov_services_chunked.jsonl
      court_cases.jsonl          — empty (see gap #1)
      court_cases_chunked.jsonl
    vectordb/                    — Chroma HNSW index (~400 MiB)
      chroma.sqlite3
      bm25.pkl                   — pickled BM25Okapi index (~57 MiB)
    eval/
      eval_set.jsonl             — 64 verified ground-truth Q/A
      results_*.jsonl            — per-run evaluation output
  scripts/
    # data collection
    scrape_adilet.py
    scrape_zqai.py
    scrape_egov.py
    scrape_sud_gov.py
    clean_and_chunk.py
    validate_jsonl.py
    gen_synthetic_qa.py

    # retrieval stack
    build_index.py               — embeds every chunk into ChromaDB
    build_bm25.py                — builds the BM25 pickle
    hybrid_retriever.py          — HybridRetriever (RRF + boost + rerank)
    urgency_classifier.py        — classify_urgency + prompt fragments
    ask.py                       — CLI: ask a question

    # evaluation & diagnostics
    build_eval_set.py            — writes eval_set.jsonl (with verification)
    run_eval.py                  — Hit@1, Hit@5, MRR, per-category
    profile_pipeline.py          — per-stage latency profile
    test_urgency_e2e.py          — 5-question urgency smoke test
  logs/                          — one .log per scraper + pipeline logs
  requirements.txt
  README.md                      — this file

# outside kz-legal-rag/, in the parent repo:
rag_server/app.py                — Flask bridge between avatar and retrieval
src/hooks/useChat.jsx            — frontend: RAG call → Groq → MangiSoz TTS
```

## Setup

```bash
cd kz-legal-rag
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 -m playwright install chromium   # only for the (blocked) sud.gov.kz probe
```

`requirements.txt` covers scraping, embeddings, ChromaDB, BM25, and the
cross-encoder reranker. First `build_index.py` / `ask.py` run downloads
`intfloat/multilingual-e5-base` (~1.1 GiB) and
`BAAI/bge-reranker-v2-m3` (~2.3 GiB) to `~/.cache/huggingface/`.

## 1 — Data collection

Every scraper is idempotent: it skips already-downloaded raw files and
already-emitted JSONL rows. Order matters because `gen_synthetic_qa.py`
consumes `laws.jsonl`, and `clean_and_chunk.py` consumes the four
sources.

```bash
python3 scripts/scrape_adilet.py            # ~1 min  (11 codes × RU+KK)
python3 scripts/scrape_zqai.py              # ~10 s   (only /api/news; see gap #2)
python3 scripts/scrape_egov.py              # ~30 min for the full ~840/lang
python3 scripts/scrape_sud_gov.py           # aborts on reCAPTCHA (gap #1)
python3 scripts/gen_synthetic_qa.py         # 11 753 synthetic QA pairs
python3 scripts/clean_and_chunk.py          # normalize + chunk all four files
python3 scripts/validate_jsonl.py           # summary report
```

Rate limiting: 1–2 s between requests to any single host, honest
`User-Agent`, TLS verification disabled only for adilet.zan.kz whose
certificate chain does not verify against the default trust store.

### Record counts (2026-07-13)

| file | records | ru | kk |
|---|---:|---:|---:|
| laws.jsonl | 10 164 | 5 085 | 5 079 |
| qa_pairs.jsonl | 11 762 | 8 235 | 3 527 |
| egov_services.jsonl | 1 584 | 791 | 793 |
| court_cases.jsonl | 0 | — | — |
| **subtotal (source)** | 23 510 | 14 111 | 9 399 |
| laws_chunked.jsonl | 34 843 | 13 669 | 21 174 |
| qa_pairs_chunked.jsonl | 16 799 | 8 244 | 8 555 |
| egov_services_chunked.jsonl | 1 986 | 1 143 | 843 |
| court_cases_chunked.jsonl | 0 | — | — |
| **subtotal (chunked)** | 53 628 | 23 056 | 30 572 |
| **grand total** | 77 138 | 37 167 | 39 971 |

Note the qa_pairs breakdown: 11 753 rows are synthetic
(`"source": "synthetic"`, `"is_synthetic": true`); 9 are real news items
from zqai.kz. Every synthetic answer preserves `source_law_id` and
`source_article_num` so downstream consumers can trace back to the
grounding article. See gap #2 for the "why synthetic".

### Output schemas (unchanged; kept here for reference)

**`laws.jsonl`**:
```json
{
  "law_id": "K2500000214",
  "law_name": "Налоговый кодекс РК",
  "article_num": "22",
  "chapter": "Глава 3. …",
  "text": "…",
  "lang": "ru",
  "status": "active",
  "date_effective": "2025-07-01",
  "source_url": "https://adilet.zan.kz/rus/docs/K2500000214"
}
```

**`qa_pairs.jsonl`**:
```json
{
  "question": "…",
  "answer": "…",
  "date": null,
  "topic_category": "penalty",
  "lang": "ru",
  "source": "synthetic",
  "is_synthetic": true,
  "generation_mode": "templates",
  "source_law_id": "K1500000414",
  "source_article_num": "54",
  "source_url": "https://adilet.zan.kz/rus/docs/K1500000414"
}
```

**`egov_services.jsonl`**:
```json
{
  "service_name": "…",
  "category": "…",
  "description": "…",
  "required_docs": ["…"],
  "steps": ["…"],
  "requires_eds": true,
  "lang": "ru",
  "source_url": "https://egov.kz/cms/ru/services/…",
  "cost": "Бесплатно",
  "term": "5 рабочих дней",
  "government_body": "…",
  "result_of_service": "…"
}
```

Extra fields kept alongside the required schema for downstream use.

**`*_chunked.jsonl`** files repeat every field from the source record
and add `chunk_text` (the chunk body, ~400 tokens with 50-token
overlap), `chunk_index`, and `chunk_total`. Token counts use `tiktoken`
(`cl100k_base`).

## 2 — Retrieval architecture

### Vector index

`build_index.py` embeds every `chunk_text` in the three
`*_chunked.jsonl` files with **`intfloat/multilingual-e5-base`** (both
documents and queries carry the required `"passage: "` / `"query: "`
prefixes) and writes them to a ChromaDB persistent collection at
`data/vectordb/`. Metric: cosine. Metadata per row: `source`, `law_id`,
`law_name`, `article_num`, `lang`, `source_url`, `status`,
`chunk_index`.

- 53 628 vectors, 768 dims, ~54 min on Apple MPS one-time build
- Idempotent: skips reindex if the collection count already matches the
  source file line count

### BM25 index

`build_bm25.py` writes a `rank_bm25.BM25Okapi` over the same corpus to
`data/vectordb/bm25.pkl` (~57 MiB). Tokenizer is a Cyrillic-aware
regex with **no stemming** — Russian legal terms need to match
themselves exactly ("нетрудоспособности" ↔ "нетрудоспособности"), and
generic stemmers break Kazakh agglutination.

Idempotent: skips rebuild when the pickle is newer than every source
JSONL.

### Hybrid retrieval

[`scripts/hybrid_retriever.py`](scripts/hybrid_retriever.py) exposes
`HybridRetriever` which orchestrates the whole thing:

1. **Vector top-20** — dense candidates
2. **BM25 top-20** — lexical candidates, on the query PLUS a curated
   colloquial→legal synonym expansion (only for BM25; the dense
   embedder already handles synonymy):
   - RU: `уволить` → `расторжение / прекращение / инициативе / работодателя`
   - RU: `больничный` → `нетрудоспособности / нетрудоспособность`
   - KK: `ауру` → `қабілетсіздігі`
   - KK: `шығара` → `бұзу / тоқтату`
3. **RRF fusion** — `score(doc) = Σᵢ 1 / (60 + rank_i(doc))`
4. **Article-number hard-include** — if the query says "статья 54",
   "ст. 54" or "N-бап", chunks with that `article_num` are prepended
   (bounded by `boost_cap=2`). A **code-name hint** map narrows the
   boost to the correct code when the query names one:
   `"трудового кодекса"` → only `K1500000414` chunks.
5. **Cross-encoder rerank** — top-20 fused candidates rescored by
   **`BAAI/bge-reranker-v2-m3`**. Boosted head IDs are exempt (the user
   explicitly asked for that article; a reranker doesn't get to demote
   them).
6. Return top-K with `document`, `metadata`, `distance`, `bm25_score`,
   `fused_score`, `rerank_score`, `boosted`.

### CLI

```bash
python3 scripts/ask.py "Могут ли меня уволить во время больничного?"
python3 scripts/ask.py --lang kk "ИП тіркеу үшін не қажет?"
python3 scripts/ask.py --top-k 10 --no-rerank "…"
```

Output shows the top-K with per-signal scores and BOOSTED tags. If
`ANTHROPIC_API_KEY` is set, `ask.py` also generates a grounded answer
via Claude Sonnet. Without a key, it stays retrieval-only.

## 3 — Urgency classifier

[`scripts/urgency_classifier.py`](scripts/urgency_classifier.py)
classifies each incoming question into three levels — `normal` /
`sensitive` / `urgent` — plus a category slug (`unpaid_wages`,
`coerced_resignation`, `illegal_dismissal`, `domestic_violence`,
`arrest_detention`, `debt_collection`, `eviction`, `consumer_scam`,
`none`) and a `confidence ∈ [0,1]`.

Implementation is deliberately keyword-weighted (no LLM) — fast,
deterministic, testable. RU and KK patterns are tuned against real
Kazakh legal-hotline complaints. Time-pressure markers ("уже 3
месяца", "срочно", "бүгін") bump the level up one step.

The server calls `classify_urgency()` on every request and returns:
- `urgency: {level, category, confidence, matched}`
- `prompt_addendum`: an instruction fragment for the LLM. For
  `urgent`, a full advocate template ("name the violation + 3 concrete
  steps + contacts, imperative mood, no hedging"); for `sensitive`,
  a follow-up invitation; for `normal`, empty.

The frontend prepends the addendum for `urgent` (dominant framing),
appends for `sensitive`. For `urgent` the response cap is also raised
from 150 to 260 words (the 3-paragraph advocate template needs room).

Server-side log format:
```
❓ [urgent/unpaid_wages] 'Мне не платят зарплату уже 3 месяца...'
❓ [sensitive/none]      'Хочу подать в суд на бывшего мужа...'
❓ [normal]              'Как зарегистрировать ИП'
```

## 4 — Evaluation

64 verified ground-truth questions in `data/eval/eval_set.jsonl` across
labor / tax / criminal / admin / civil / procedural / egov, split 39 RU
/ 25 KK, mixed formal and colloquial phrasing. Every `expected_law_id`
+ `expected_article_num` is verified against `laws.jsonl` at build
time; questions that can't be verified are dropped rather than
guessed.

```bash
python3 scripts/build_eval_set.py       # writes/updates eval_set.jsonl
python3 scripts/run_eval.py             # with reranker (default)
python3 scripts/run_eval.py --no-rerank # baseline for A/B
```

Metrics: **Hit@1**, **Hit@5**, **MRR**, **lang_match@5** (fraction of
top-5 in the question's language), per-category Hit@5, and the 10
worst-performing queries.

### Numbers on the current index (2026-07-13)

|                    | no_rerank | with rerank | delta |
|--------------------|----------:|------------:|------:|
| Hit@1              | 37.5%     | **65.6%**   | +28.1 |
| Hit@5              | 75.0%     | **85.9%**   | +10.9 |
| MRR                | 0.5055    | **0.7341**  | +0.229 |
| lang_match@5       | 100%      | 100%        | ±0 |

Per-category Hit@5 with reranker: tax 100%, labor 92%, admin 100%,
civil 93%, procedural 86%, criminal 60%, egov 60%. Criminal & egov are
the outstanding pain points — criminal because "ответственность"
appears everywhere in Civil Code too; egov because the retriever
sometimes prefers a semantically-close service over the exact one.

## 5 — Server & frontend integration

**`rag_server/app.py`** (Flask, port 8000):
- On boot: loads Chroma + BM25 pickle + e5-base + bge-reranker
- `POST /rag {question, n_results?, lang?}` →
  `{context, chunks, citations, elapsed_ms, detected_lang, urgency, prompt_addendum}`
- Language detection is done from the question text (`ә/ғ/қ/…`
  → `kk`, else `ru`) — beats the UI-language toggle, so a Kazakh user
  typing Russian gets a Russian answer.
- Retrieved chunks are reordered "same-language-first" before context
  assembly (cross-language chunks stay in the tail as auxiliary
  context).
- `GET /health` → collection size + model info.

**`src/hooks/useChat.jsx`** (React):
- Calls `/rag`, reads `urgency` + `prompt_addendum` + `context`
- Builds a system prompt via `buildGroundedPrompt(ctx, questionLang)`
  keyed on the question's own language
- Prepends the urgent-advocate template when urgent; appends the
  sensitive-invitation fragment when sensitive
- Sends system + user to Groq's `llama-3.3-70b-versatile`
  (`GROQ_API_URL`, key in the file)
- Sends the returned text to MangiSoz TTS, plays the audio blob and
  runs lipsync on the R3F avatar

## Known gaps

1. **`court_cases.jsonl` is empty — sud.gov.kz is protected by reCAPTCHA v2
   and returns empty results to programmatic requests.** Verified with
   both `requests` and Playwright/Chromium. Per project scraping
   rules, no bypass was attempted. This is a documented limitation,
   not a bug. Collecting court decisions requires an official
   court-provided data feed or `office.sud.kz` back-office
   credentials.

2. **Zqai.kz `/questions` endpoint no longer exists → synthetic dataset.**
   Playwright walkthrough of every visible route on 2026-07-10 found
   only `/api/news` and `/api/events` XHRs; the compiled React bundle
   references no `/api/questions`. The 9 real records in
   `qa_pairs.jsonl` come from `/api/news`. To cover the requested QA
   source we generated 11 753 synthetic pairs from law articles rather
   than presenting news items as user questions. Every synthetic row
   carries `"source": "synthetic"` and `"is_synthetic": true` so
   downstream consumers can filter.

3. **Digital Code (`Цифровой кодекс РК`)** — collected. Document ID
   `K2600000255` verified on 2026-07-10 (title matches in RU and KK).

4. **Hardcoded Groq API key returns HTTP 403.** The fallback key
   embedded in `src/hooks/useChat.jsx` was rotated/revoked — the
   frontend now depends on an external key. Set `VITE_GROQ_API_KEY` in
   an `.env` (or hard-code a new key on line 4). Without a valid key,
   retrieval still works but no generated answer is produced.

## Known quirks

### Reranker cold-start on MPS (~8 s)

`BAAI/bge-reranker-v2-m3` on Apple MPS incurs a one-time ~8 s penalty
on its first real inference after server boot (kernel compile + weight
upload). Once warm, each 20-pair prediction takes ~1.2 s. Measured via
`scripts/profile_pipeline.py`. Not currently mitigated; a dummy
predict-on-boot would shift the cost out of the first user request.

### Vector search cold-start (~5 s)

Same story on the embedding path: first real query embed + Chroma HNSW
touch is ~5 s on MPS, then ~200 ms warm. Also fixable with an
`init_rag()` warm-up query.

### BM25 constant cost (~880 ms/query)

`BM25Okapi.get_scores()` from `rank-bm25` is pure Python over 53 k
tokenized rows. This is inherent to the library, not a bug. If it
becomes a bottleneck, replace with a numpy/rank-bm25 fork or move to
Tantivy/Whoosh.

### Prompt-example priming — LLM cites the example number

The RU/KK grounded prompt in [useChat.jsx](/../src/hooks/useChat.jsx)
contains a citation example — `"например: «Согласно ст. 58 Трудового
кодекса…»"`. When the retrieved context also happens to contain
article 58 (a very common neighbour to art. 54 for labour queries),
the LLM latches onto the example number and outputs "ст. 58" even
when the top retrieval was "ст. 54". Documented; fix pending — the
example should use a placeholder like "ст. N" or reference the
top-ranked article dynamically.

### Adilet body-length gate — clarified

`fetch_document()` runs a two-part validity gate on every downloaded
HTML body ([scrape_adilet.py:113–121](scripts/scrape_adilet.py)):

1. **Size floor**: `len(html) >= 4096` bytes. Adilet error / empty
   pages come back at 1–2 KiB; any real law body is 100 KiB+.
2. **Branding marker**: at least one of `"ИПС"` (RU acronym for
   Информационно-правовая система), `"Әділет"` (site name in Kazakh
   Cyrillic — present on **both** RU and KK pages), or the domain
   literal `"adilet.zan.kz"`. If none is present the page is treated
   as an interstitial / redirect.

Sizes 633 KiB – 3.2 MiB seen in the first 11:40 run were **not** size
failures — they failed the marker check because the original code
only looked for `"ИПС"`, which does not appear on Kazakh pages. The
log message now identifies which specific gate failed so future
regressions are trivial to attribute. No upper size threshold — the
Adilet Tax Code KK edition alone is ~3 MiB.

### Adilet text extraction — inline links

Earlier versions used `node.get_text("\n")` which inserted a newline
between every adjacent NavigableString in the DOM, splitting inline
`<a>Законом</a>` links into their own lines. Fixed by
[`extract_body()`](scripts/scrape_adilet.py) — every BLOCK-level tag
gets an explicit `\n`; the tree is then flattened with a single-space
separator so inline elements (`a`, `b`, `i`, `strong`, `em`, `span`)
stay in-line. All ~10 k articles were re-parsed from cached HTML on
2026-07-10; no network re-fetch was needed.

### egov service parser — DOM-based extraction

Earlier the egov parser used a text-line matcher that (a) split each
`<li>` step into fragments whenever an inline `<a>` tag appeared and
(b) sometimes bled `service_name` into the `cost` / `term` fields
because the line-scan didn't respect DOM boundaries. Rewritten to use
DOM traversal: `_field_items_for()` walks `<div class="field-label">`
→ `<div class="field-items">` siblings; `_list_after_header()` finds
the "Как получить услугу онлайн" header and takes one entry per
`<li>` via `li.get_text(' ', strip=True)`. One `<li>` = one array
element, always.

### Synthetic QA — strict category guards + repealed-article filter

The synthetic QA generator originally over-triggered category
templates (e.g. any occurrence of "срок" was treated as a deadline
signal, producing "В какие сроки нужно Хищение…?" from a Criminal
Code article). Rewritten with high-precision patterns — deadline
requires an explicit numeric time interval, penalty requires
`наказывается`/`жазаланады`, documents requires "перечень
документов" / "прилагаются следующие". Every subject is quoted
(«…») so grammatical case never breaks the question. 306 fully
repealed articles are detected via "Сноска. Статья N исключена
Законом" / "N-бап алып тасталды" markers and skipped for QA
generation; laws.jsonl records now carry a `status: active |
repealed` field.

## Idempotency and reruns

- `scrape_adilet.py`: skips a document when
  `data/raw/adilet/{ID}.{lang}.html` is already ≥1 KiB; skips
  articles already in `laws.jsonl` keyed on
  `(law_id, article_num, lang)`.
- `scrape_zqai.py`: dedupes by SHA-1 of the `question` field.
- `scrape_egov.py`: skips services already in `egov_services.jsonl`
  keyed on `(source_url, lang)`; caches every fetched HTML.
- `scrape_sud_gov.py`: writes nothing when blocked; safe to rerun.
- `gen_synthetic_qa.py`: purges pre-existing synthetic rows before
  regeneration by default (`--no-purge-existing` disables); real
  zqai rows are preserved.
- `build_index.py`: skips reindex if collection count already matches
  expected chunk count.
- `build_bm25.py`: skips rebuild if pickle mtime > every source
  JSONL mtime.

## Logs

Every scraper and pipeline stage writes a timestamped log to `logs/`:

```
logs/adilet_scrape.log
logs/zqai_scrape.log
logs/egov_scrape.log
logs/sud_gov_kz_scrape.log
logs/clean_and_chunk.log
logs/gen_synthetic_qa.log
logs/build_index.log
```

The Flask RAG server prints per-request lines to stdout (redirect to
a file if you want a persistent record):

```
❓ [urgent/unpaid_wages] 'Мне не платят зарплату уже 3 месяца...'
📄 5 chunks · 1179 ms · lang filter: all
  1. Трудовой кодекс РК ст. 113 (ru, vec=0.171 bm25=35.40)
  2. Трудовой кодекс РК ст. 54  (ru, vec=0.170 bm25=34.42)
  …
```
