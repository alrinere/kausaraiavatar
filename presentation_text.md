# Building AI Avatars: From Python to Production
### Presentation Script — Auyeskhan Alibekov (~10 minutes)

---

## 1. Initial Goal
*(~2.5 minutes)*

I joined this track — "Building AI Avatars: From Python to Production" at ISSAI, Nazarbayev University — with no requirement of prior programming experience. The program ran for six weeks, five days a week, combining in-person lectures and workshops with hands-on practice and mentor support, in teams of two to three students.

The goal set for the track was ambitious: go from zero Python knowledge to a fully working, voice-interactive 3D AI avatar deployed in the browser — able to understand Kazakh, Russian, or English, think using a large language model, and speak back with synchronized lip movement.

Concretely, the track defined three deliverables:
- A **working AI avatar**: a voice-interactive 3D avatar built with Python, MangiSoz ASR/TTS, the Oylan LLM, React, and Three.js.
- A **mini-research report**: a structured prompt-engineering experiment with measured results and charts.
- A **final presentation**: a 10–15 minute live demo with Q&A.

The broader motivation behind the track was educational impact — building AI tools that speak the Kazakh language natively, since most commercial AI assistants and TTS systems (ElevenLabs, OpenAI, Google) do not support Kazakh at all. My personal goal going in was to not just complete the curriculum, but to push the project toward a real, useful application rather than a toy demo — which is where the project eventually evolved into a **Kazakhstani legal assistant**, a voice AI avatar that answers questions about a person's legal rights, grounded in real articles of Kazakhstan's laws.

---

## 2. Knowledge and Skills Acquired
*(~4 minutes)*

The track was structured in clear stages, and each stage built directly on the last:

**Weeks 1–2 — Python Foundations & Voice Pipeline**
I started from core programming: variables, functions, loops, files, and JSON — practiced by building a "Smart Dictionary" that translated Kazakh↔Russian using structured JSON data. In week two, I learned how modern AI systems are actually wired together in practice: REST APIs, HTTP requests, and JSON payloads, calling MangiSoz ASR (speech-to-text), the Oylan LLM, and MangiSoz TTS (text-to-speech) individually, then chaining them into a single pipeline — my first working voice prototype, running entirely in the terminal: voice in, text out, LLM response, voice out.

**Week 3 — Prompt Engineering & Research Methodology**
I learned how to actually control LLM behavior — system prompts, few-shot examples, temperature — and used these to build distinct AI "personalities" (a strict math teacher, a friendly tutor, a museum guide). This turned into a real research exercise: designing a structured experiment with 10 test questions across 3–5 prompt variants, measuring latency and answer quality, visualizing the results with Matplotlib, and writing up a short research report with charts and conclusions. This was my first hands-on experience with experimental methodology applied to AI systems rather than just using them.

**Week 4 — Web Development & 3D Avatar Integration**
I learned web fundamentals — HTML, CSS, JavaScript, and React (components, state, hooks) — and built a working chat interface calling the Oylan API. Then I moved into 3D: Three.js, GLB models, morph targets, and visemes, learning how lip-sync actually works technically (mapping TTS audio duration to mouth movement) and integrating the full ASR → LLM → TTS pipeline into a 3D avatar running in the browser.

**Weeks 5–6 — Capstone & Independent Extension**
In the capstone phase, my team and I went beyond the base curriculum. On top of the working avatar pipeline, I designed and built a **Retrieval-Augmented Generation (RAG) system** — since the LLM alone cannot be trusted to answer legal questions without hallucinating. This meant learning, on my own initiative:
- Web scraping and data engineering (building scrapers for Kazakhstan's official legal portal `adilet.zan.kz`, the e-government portal `egov.kz`, and a news Q&A source, with deduplication and idempotent pipelines).
- Text chunking and tokenization (~400-token chunks using `tiktoken`).
- Vector embeddings and vector databases (`intfloat/multilingual-e5-base` embeddings, ChromaDB with HNSW indexing, ~53,600 vectors).
- Classical information retrieval (BM25 lexical search) alongside dense retrieval, and how to combine both with **Reciprocal Rank Fusion**.
- Cross-encoder reranking (`BAAI/bge-reranker-v2-m3`) to significantly improve precision.
- Building and running a formal **evaluation set** (64 verified Q&A pairs) and computing standard IR metrics: Hit@1, Hit@5, and MRR.
- Backend service design: a Flask microservice bridging the frontend to the retrieval pipeline, with model warm-up to avoid cold-start latency, language auto-detection, and a rule-based urgency classifier for sensitive legal situations.

Overall, the track took me from writing my first Python script to independently designing, building, and *evaluating* a multi-component AI retrieval system — spanning data engineering, machine learning, backend services, and full-stack web/3D development.

---

## 3. Key Outcomes
*(~3 minutes)*

**The base deliverable:** a fully working, voice-interactive 3D AI avatar in the browser that listens (MangiSoz ASR), thinks (Oylan LLM), and speaks (MangiSoz TTS) with real-time lip-sync — completing the track's core objective end-to-end.

**Beyond the base track — the legal assistant extension:**

- **A self-built legal dataset for Kazakhstan**, collected from four public sources: 10,164 articles from 11 official codes (Labor, Tax, Criminal, Civil, Digital, Administrative, and others) via `adilet.zan.kz`, 1,584 government-service entries from `egov.kz`, real news Q&A, and 11,753 synthetic Q&A pairs generated from the source articles — roughly 53,600 vectors after chunking, in both Kazakh and Russian.
- **A working hybrid retrieval system** combining dense embeddings, BM25 keyword search, and cross-encoder reranking, measurably improving accuracy: reranking lifted **Hit@1 from 37.5% to 65.6%** and **MRR from 0.506 to 0.734** on a 64-question evaluation set — a result I obtained and validated myself, not just claimed.
- **A grounded, hallucination-resistant answer pipeline**: every answer the avatar gives is required to cite a specific article of Kazakhstani law, and the system explicitly says "not found in the provided sources" rather than inventing an answer when retrieval fails — directly solving the core trust problem of using general LLMs for legal questions.
- **Bilingual voice interaction (Kazakh + Russian)** with automatic language detection and language-aware reordering of retrieved context — addressing a real gap, since no major commercial TTS/ASR provider natively supports Kazakh.
- **A rule-based urgency classifier** that detects sensitive or urgent situations (e.g. unpaid wages, detention) from the user's phrasing and automatically restructures the response into an actionable "violation + concrete steps + contacts" format.
- **A parallelized TTS pipeline** that splits the LLM's answer into two halves and synthesizes speech for both simultaneously, cutting perceived response latency roughly in half.

**In summary:** I completed the full track curriculum — Python, API integration, prompt engineering with a research report, web development, and 3D avatar integration — and then independently extended it into a specialized, evaluated, production-shaped RAG application: a bilingual AI avatar that gives Kazakhstani citizens legally grounded answers about their rights, backed by measured retrieval accuracy rather than anecdotal impressions. This experience gave me practical, end-to-end skills across the modern AI stack: data collection, retrieval and embeddings, LLM integration, evaluation methodology, and full-stack/3D product delivery — skills I plan to build on further in NLP and applied ML.

---

*(Total: ~9.5–10 minutes at a natural speaking pace)*
