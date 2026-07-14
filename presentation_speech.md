# Speech Script
### ~10 minutes, natural pace

---

## 1. Initial Goal

Hello everyone. My name is Auyeskhan, and today I want to walk you through a project that started with zero lines of code and ended up as something I genuinely didn't expect to build.

So — the track. "Building AI Avatars: From Python to Production." Six weeks, five days a week, at ISSAI, Nazarbayev University. The idea was simple — take students who may have never written a single line of Python, and by the end, have them build a working AI avatar. Not just a chatbot. An actual 3D character in the browser that can hear your voice, understand what you're saying, think of a response, and speak it back to you — with lip-sync, facial expressions, the whole thing. And it had to work in Kazakh, Russian, or English.

That was the track's goal. My personal goal was a bit different. I didn't want to just follow the curriculum and stop. I wanted to build something that actually solves a problem. Something people could use. And the problem I picked was legal access — because in Kazakhstan, most people don't know their rights. They don't know what the Labor Code says about firing them during sick leave. They don't know what documents they need for a government service. And if they Google it, they get outdated information, or worse — AI that just makes things up.

So I decided: I'm going to build an AI avatar that answers legal questions — but only using real laws. Real articles. Real codes of Kazakhstan. If it doesn't know — it says "I don't know." No guessing. No hallucination.

And here's the thing — this doesn't exist yet. Not in Kazakh. No major AI company — not OpenAI, not Google, not ElevenLabs — supports Kazakh voice natively. So what we built here is genuinely the first system of its kind.

---

## 2. Knowledge and Skills Acquired

Now, how did we get there? Let me walk you through it week by week, because the learning curve was honestly steep — in a good way.

**Weeks one and two** were all about foundations. Python from scratch — variables, functions, loops, reading files, working with JSON. And then immediately into the real stuff: APIs. We learned how to call AI services over the internet — MangiSoz for speech recognition, Oylan as the language model, MangiSoz again for text-to-speech. And by the end of week two, we had our first working prototype. You speak into the microphone, it converts your voice to text, sends it to the AI, gets a response, and reads it back to you. All in the terminal. No interface, no graphics — just a pipeline that works. And that moment — hearing the AI respond to your voice for the first time — that's when it clicks. That's when you realize what you're building.

**Week three** was about prompt engineering — which is essentially the art of telling an AI how to behave. You give it a role, you give it rules, you give it examples, and suddenly the same model can act like a strict math teacher, a friendly tutor, or a museum guide. Same brain, completely different personality. And we didn't just play with it — we ran a real experiment.

I designed what I called the Oylan Cross-Language Experiment. The question was simple: does the Oylan LLM answer physics questions equally well in Kazakh, Russian, and English? So I wrote 20 physics questions — explanations, calculations, and questions about Kazakhstan specifically, like the physics of Baikonur launches or seismic risks in Almaty. Each question was written natively in all three languages. Each was tested with and without a system prompt. That's 120 answers total. And I didn't stop there — I ran the same experiment on Gemini 2.5 Flash and GPT-OSS-120B through Groq, so I could compare. Every single answer was scored on correctness, clarity, and whether the model actually stayed in the right language. The results gave us real data on where Oylan shines and where it struggles — which is exactly what research is supposed to do.

**Week four** — we went visual. HTML, CSS, JavaScript, React. We built a web interface, then we brought in Three.js — that's the library that lets you render 3D graphics in the browser. We loaded a 3D avatar model, learned about morph targets — which are basically different face shapes that you blend together to create expressions — and visemes, which are mouth positions that correspond to sounds. You map the audio to the right mouth shapes, and suddenly your avatar is actually talking. Lips moving in sync with the voice. It looks alive.

By the end of week four, the full pipeline was running in the browser. You speak — the avatar hears. It thinks. It responds. Its mouth moves with the words. That's four AI systems working together in real time — speech recognition, language model, text-to-speech, and 3D animation. All connected.

**Weeks five and six** — this is where I went beyond the curriculum. The avatar could talk, but it was just a general chatbot at this point. To make it a legal assistant, I needed to solve the biggest problem in AI right now — hallucination. Language models sound confident even when they're completely wrong. And for legal advice, that's not just annoying — it's dangerous.

The solution is called RAG — Retrieval-Augmented Generation. Instead of letting the AI answer from memory, you first search a database of real documents, pull out the relevant information, and then tell the AI: "Answer based only on this. If it's not here, say you don't know." The AI becomes grounded. It can only use what you give it.

But to build a RAG system, you need data. And there was no ready-made dataset of Kazakhstani law. So I built one. I wrote scrapers — automated programs that go through websites and extract structured data — for the official legal portal adilet.zan.kz, where I pulled 10,164 articles from 11 codes of Kazakhstan. The Labor Code, the Tax Code, the Criminal Code, the Civil Code, the brand new Digital Code — all of them. Both Kazakh and Russian versions. I also scraped 1,584 government service entries from egov.kz — things like "how to register a business" or "what documents do I need for a passport." And then I generated 11,753 synthetic question-answer pairs from the law articles to help the system learn the patterns of how people actually ask legal questions. Every synthetic answer still links back to a real article number.

All of this data — after chunking it into pieces the AI can process — gave me roughly 53,600 vectors in the database. That's 53,600 searchable pieces of Kazakhstani law.

And I didn't just throw them into a basic search. I built a hybrid retrieval system. One search uses vector embeddings — it understands meaning, so "got fired" matches "termination of employment contract." The other search uses BM25 — a classical keyword method that catches exact legal terms the vector search might miss. I combined both using a technique called Reciprocal Rank Fusion, and then on top of that, I added a cross-encoder reranker — a separate AI model that looks at the top results and reorders them by actual relevance.

---

## 3. Key Outcomes

So — what came out of all this?

Let me start with the numbers, because I think they speak for themselves.

53,600 vectors indexed. 11 official codes of Kazakhstan covered. 10,164 real law articles. 1,584 government services. 11,753 synthetic Q&A pairs. 120 LLM answers manually scored in the research experiment. 3 models benchmarked. And 64 hand-verified evaluation questions to measure whether the system actually finds the right law — not "I think it works," but measured, with standard information retrieval metrics.

And here's what the reranker did. Without it, the system found the correct law article as its top result 37.5 percent of the time. With the reranker — 65.6 percent. That's a 28-point jump. The overall retrieval score — MRR — went from 0.506 to 0.734. A 45 percent improvement. Just by adding one more layer of intelligence to the search.

But the numbers are only half the story. Let me tell you what makes this system actually useful.

First — it doesn't hallucinate. Every answer the avatar gives has to cite a specific article of a specific law. "According to Article 54 of the Labor Code of the Republic of Kazakhstan..." If the answer isn't in the retrieved documents, the system says so. It doesn't guess. For legal advice, this is everything. You cannot have an AI making up laws.

Second — it speaks Kazakh. Natively. Not translated, not approximated. The MangiSoz ASR and TTS systems are the only production-quality speech tools for the Kazakh language today. No international AI company offers this. So this project fills a gap that the biggest tech companies in the world haven't filled.

Third — it understands urgency. I built a classifier that detects when someone is in a critical situation — unpaid wages for months, wrongful detention, domestic issues. When it detects urgency, the response automatically restructures. Instead of a general explanation, you get: here's what's being violated, here are three concrete steps you should take right now, and here are the contacts to call. Because when someone is in trouble, they don't need a lecture — they need a plan.

Fourth — it's fast. The text-to-speech step is usually the bottleneck — you're waiting for the AI to finish generating audio before the avatar can speak. So I parallelized it. The response gets split into two halves, and both are synthesized at the same time. The result: response time is cut nearly in half. The avatar starts speaking almost immediately.

And fifth — everything is reproducible. Every scraper, every chunker, every index builder is in the codebase and is idempotent — you can rerun it, and it picks up where it left off without duplicating anything. New laws get passed? Rerun the pipeline. New codes get added? Drop them in. The system is designed to grow.

So to wrap up — six weeks ago, I had never written a line of Python. Today, I'm standing here with a full-stack AI application: a 3D avatar that listens in Kazakh or Russian, retrieves real laws from a database I built myself, generates grounded answers through a large language model, speaks them back with synchronized lip movement, and has its retrieval accuracy measured and documented — not estimated, not assumed, measured.

The skills I gained span the entire modern AI stack — data collection and web scraping, NLP and embeddings, information retrieval, LLM integration and prompt engineering, evaluation methodology, backend service design, and frontend development with React and Three.js.

This project showed me that the gap between "learning to code" and "building something real" is smaller than people think — if you're willing to go beyond the assignment.

Thank you.
