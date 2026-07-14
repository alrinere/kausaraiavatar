# Building AI Avatars: From Python to Production
### Auyeskhan Alibekov — Slide Text

---

## Slide: 1. Initial Goal

- 6-week ISSAI/NU track: from zero programming experience to a working AI product
- **Goal:** build a voice-interactive 3D AI avatar that hears, thinks, and speaks — in Kazakh, Russian, or English
- Deliverables: working avatar, mini-research report, final live demo
- Tech stack: Python, MangiSoz ASR/TTS, Oylan LLM, React, Three.js
- Personal goal: push beyond a curriculum demo — build something people can actually use
- **Result:** a bilingual AI legal assistant for citizens of Kazakhstan, grounded in real law — the first of its kind in Kazakh language

---

## Slide: 2. Knowledge and Skills Acquired

**Weeks 1–2 — Python & Voice Pipeline**
- Python from scratch: variables, functions, loops, JSON
- REST APIs, HTTP, requests library
- Chained MangiSoz ASR → Oylan LLM → MangiSoz TTS into a working voice prototype in terminal

**Week 3 — Prompt Engineering & Mini-Research**
- Controlling LLM behavior: system prompts, few-shot examples, temperature
- Designed distinct AI personalities (strict teacher, friendly tutor, museum guide)
- **Oylan Cross-Language Experiment:** 20 physics questions × 3 languages (KK/RU/EN) × 2 conditions = 120 answers
- Benchmarked Oylan against Gemini 2.5 Flash and GPT-OSS-120B (Groq)
- Scored every answer on correctness, clarity, and language compliance
- Visualized results with Matplotlib — latency, quality, system prompt impact

**Week 4 — Web & 3D Integration**
- HTML/CSS/JS, React (components, state, hooks)
- Three.js, GLB models, morph targets, visemes
- Full ASR → LLM → TTS pipeline integrated into a 3D avatar with lip-sync in the browser

**Weeks 5–6 — Capstone: Built an Entire RAG System From Scratch**
- Web scraping & data engineering (adilet.zan.kz, egov.kz)
- Vector embeddings & databases (ChromaDB, multilingual-e5-base)
- Hybrid search: dense + BM25 + Reciprocal Rank Fusion
- Cross-encoder reranking (BAAI/bge-reranker-v2-m3)
- Built a formal evaluation pipeline with standard IR metrics
- Designed a Flask backend microservice with warm-up, language detection, urgency classification

---

## Slide: 3. Key Outcomes

**The numbers**
- **53,600 vectors** indexed — covering 11 official codes of Kazakhstan (Labor, Tax, Criminal, Civil, Digital, Administrative, and more)
- **10,164 real law articles** scraped from the official legal portal (adilet.zan.kz) — both Kazakh and Russian versions
- **1,584 government service entries** from egov.kz
- **11,753 synthetic Q&A pairs** generated from source articles to improve retrieval
- **120 LLM answers** manually scored in the cross-language research experiment
- **3 models benchmarked** (Oylan, Gemini 2.5 Flash, GPT-OSS-120B)
- **64 verified evaluation questions** to measure retrieval accuracy — not guessing, measuring

**What reranking did**
- Hit@1: **37.5% → 65.6%** (+28 points)
- Hit@5: **75.0% → 85.9%**
- MRR: **0.506 → 0.734** (+45%)

**What makes this different**
- Every answer cites a real article of a real law — no hallucination by design
- Bilingual Kazakh + Russian voice — no major commercial AI (OpenAI, Google, ElevenLabs) supports Kazakh TTS natively
- Urgency classifier detects critical situations and auto-restructures the response into "violation → 3 steps → contacts"
- Parallelized TTS cuts response time nearly in half
- The entire data pipeline is reproducible — every scraper, chunker, and index builder is idempotent and open-source

**From zero to this in 6 weeks**
- First line of Python → full-stack AI application with measured, evaluated retrieval
- Skills: data engineering, NLP/embeddings, LLM integration, IR evaluation, web scraping, backend services, React, Three.js, 3D lip-sync
