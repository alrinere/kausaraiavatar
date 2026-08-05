# Final Speech Script
### ~10 minutes

---

## 1. Initial Goal

Hello everyone. My name is Kausar.

Today I'll be presenting the project I completed during the "Building AI Avatars" track at ISSAI, Nazarbayev University.

So, the track was six weeks long. It was designed for students with no prior coding experience. The goal was clear — by the end, each team should have a working AI avatar. A 3D character that runs in the browser, understands your voice, generates a response, and speaks it back. In Kazakh, Russian, or English.

That was the program's goal.

But I also had my own.

I wanted to take this further and apply it to a real problem. The one I chose was legal access in Kazakhstan. A lot of people simply don't know their rights. They don't know what the Labor Code says. They don't know what documents they need for basic government services. And when they try to look it up — they either find outdated information, or they get answers from AI tools that sound correct but are actually made up.

So my goal became: build an AI avatar that answers legal questions — but only based on real Kazakh law. Real articles. Real codes. And if the answer isn't there — it says so. No guessing.

This kind of system did not exist before — especially not in Kazakh.

---

## 2. Knowledge and Skills Acquired

Let me walk you through what we learned, week by week.

**Weeks one and two** — Python fundamentals. Variables, functions, loops, file handling, JSON. Then we moved to APIs — how to send requests to AI services over the internet. We connected three systems: MangiSoz for speech recognition, Oylan as the language model, and MangiSoz again for text-to-speech.

By the end of week two, we had a working voice pipeline. You speak. The system converts it to text. Sends it to the AI. Gets a response. Reads it back.

That was our first prototype.

**Week three** — prompt engineering. This is how you control what the AI says and how it says it. You define a role, set rules, give examples. The same model can behave like a strict teacher, a friendly tutor, or a museum guide. It all depends on the prompt.

During this week, I also ran an independent experiment. I wanted to test whether the Oylan model performs equally well in Kazakh, Russian, and English. So I prepared 20 physics questions — explanations, calculations, and Kazakhstan-specific topics like Baikonur or seismic risks in Almaty. Each question was written in all three languages. Each was tested with and without a system prompt. That's 120 answers total.

I scored every answer on three criteria: correctness, clarity, and language compliance. The data showed concrete strengths and weaknesses of the model across languages. That's what I included in the mini-research report.

**Week four** — web development. HTML, CSS, JavaScript, React. Then Three.js for 3D rendering — loading avatar models, setting up facial expressions, and syncing mouth movement to audio.

By the end of that week, the full system was working in the browser. Voice in. AI processing. Spoken response. Avatar lip-sync. All connected.

**Weeks five and six** — this is where I went beyond the curriculum.

The problem was simple. The avatar could talk — but it was still a general chatbot. It could say anything. And language models are known for sounding confident even when they're wrong. For casual conversation, that's fine. For legal questions — that's a serious problem.

So I implemented RAG — Retrieval-Augmented Generation. The idea is: before the AI answers, the system searches a database of real documents. It pulls out the relevant sections. Then it tells the model — answer only based on this context. If the answer isn't here, say so.

This way, the AI is grounded. It can only work with verified information.

But I needed data for that database. And no ready-made dataset of Kazakh law existed. So I built one.

I wrote scrapers for adilet.zan.kz — the official legal portal — and extracted 10,164 articles from 11 codes of Kazakhstan. Labor, Tax, Criminal, Civil, Digital, Administrative — all of them. Both in Kazakh and Russian.

I also scraped 1,584 government service entries from egov.kz. And I generated 11,753 synthetic question-answer pairs from the law articles — each one still linked to a real article number.

After processing, the final database contained approximately 53,600 indexed entries. All searchable.

---

## 3. Key Outcomes

Now, the results.

**The system does not hallucinate.** Every response must reference a specific article of a specific law. If the information is not found — the system says that directly. For a legal application, this is the most important property. You cannot have AI making up laws.

**It supports native Kazakh voice.** MangiSoz is currently the only production-level speech system for the Kazakh language. No major provider — not OpenAI, not Google, not ElevenLabs — offers this. This project directly addresses that gap.

**Retrieval accuracy is measured.** I built a test set of 64 verified legal questions and evaluated the system using standard metrics. After adding a cross-encoder reranker, Hit@1 went from 37.5% to 65.6%. MRR went from 0.506 to 0.734. That's a 45% improvement — documented, not estimated.

**The pipeline is fully reproducible.** Every scraper, every processor, every index builder is in the codebase. When new laws are passed, you rerun the pipeline and the dataset updates. Nothing breaks. Nothing duplicates.

To summarize.

Over the course of six weeks, I went from having no experience with this kind of project to a working AI application. It includes a custom legal dataset, a hybrid retrieval system, LLM integration with grounding, bilingual voice interaction, and a 3D avatar — all with measured accuracy.

The skills I developed include data engineering, web scraping, NLP and embeddings, information retrieval, prompt engineering, evaluation methodology, backend development, and frontend work with React and Three.js.

I want to thank my mentor and the ISSAI team for their support throughout this program. The structure of the track, the access to MangiSoz and Oylan, and the guidance I received made it possible to go from fundamentals to a real product in a very short time.

Thank you.
