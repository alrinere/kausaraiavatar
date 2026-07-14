# Final Speech Script
### ~10 minutes

---

## 1. Initial Goal

Hello everyone. My name is Kausar. Today I will present a project I completed during the "Building AI Avatars: From Python to Production" track at ISSAI, Nazarbayev University.

The track was a six-week program designed for students with no prior programming experience. The objective was to build a voice-interactive 3D AI avatar that runs in the browser, supports Kazakh, Russian, and English, and connects speech recognition, a large language model, and text-to-speech into one working system.

In addition to the base curriculum, I set a personal goal: to apply this technology to a real use case. I chose legal access in Kazakhstan. Many citizens are not aware of their rights under Kazakh law. Existing AI tools either provide outdated information or generate answers that are not based on actual legal sources. My goal was to build an AI avatar that answers legal questions strictly based on real articles of Kazakh law — and clearly states when it does not have an answer.

---

## 2. Knowledge and Skills Acquired

The program was structured in stages.

In weeks one and two, we covered Python fundamentals — variables, functions, loops, file handling, and JSON. From there we moved to working with APIs: calling MangiSoz for speech recognition, Oylan as the language model, and MangiSoz for text-to-speech. By the end of week two, we had a working voice pipeline — you speak, the system converts it to text, sends it to the LLM, receives a response, and plays it back as audio.

In week three, we studied prompt engineering — how to control LLM behavior using system prompts, few-shot examples, and temperature settings. We built different AI personas: a math teacher, a tutor, a museum guide — same model, different behavior depending on the prompt.

During this week, I also conducted an independent research experiment. I called it the Oylan Cross-Language Experiment. The goal was to measure whether the Oylan LLM performs equally well in Kazakh, Russian, and English. I prepared 20 physics questions — explanations, calculations, and Kazakhstan-specific topics such as Baikonur or seismic activity in Almaty. Each question was written in all three languages and tested in two conditions: with and without a system prompt. That gave 120 total answers. Each answer was scored on correctness, clarity, and language compliance. This provided concrete data on the model's strengths and weaknesses across languages.

In week four, we moved to web development — HTML, CSS, JavaScript, and React — and then to 3D rendering with Three.js. We integrated the full voice pipeline into a browser-based 3D avatar with lip-sync. By the end of the week, the system was functional end to end: speech in, processing, spoken response with synchronized avatar animation.

In weeks five and six, I extended the project beyond the curriculum. The core problem was hallucination — language models generate confident-sounding answers even when they are factually incorrect. For legal questions, this is unacceptable.

To solve this, I implemented a RAG system — Retrieval-Augmented Generation. Instead of relying on the model's training data, the system first searches a database of real legal documents, retrieves the relevant sections, and passes them to the LLM with strict instructions to answer only based on the provided context.

There was no existing dataset of Kazakh law suitable for this purpose, so I built one. I wrote automated scrapers for adilet.zan.kz, the official legal portal, and extracted 10,164 articles from 11 codes of Kazakhstan — Labor, Tax, Criminal, Civil, Digital, Administrative, and others — in both Kazakh and Russian. I also scraped 1,584 government service entries from egov.kz and generated 11,753 synthetic question-answer pairs derived from the law articles. Each synthetic answer references a real article number.

After processing and chunking, the final dataset contains approximately 53,600 indexed entries — all searchable by the retrieval system.

---

## 3. Key Outcomes

There are three key results I want to highlight.

First, the system is grounded. Every response must reference a specific article of a specific law. If the relevant information is not found in the retrieved documents, the system states that directly. It does not generate unsupported answers. For a legal application, this is the most critical requirement.

Second, the system supports native Kazakh voice interaction. The MangiSoz ASR and TTS services are currently the only production-level speech tools for the Kazakh language. No major provider — OpenAI, Google, or ElevenLabs — offers native Kazakh support. This project addresses that gap directly.

Third, the entire data pipeline is reproducible. All scrapers, data processors, and index builders are included in the codebase and are designed to run repeatedly without creating duplicates. When new legislation is passed, the pipeline can be rerun to update the dataset.

In terms of measured performance: after adding a cross-encoder reranker to the retrieval system, Hit@1 accuracy improved from 37.5% to 65.6%, and MRR improved from 0.506 to 0.734 — evaluated on a set of 64 verified legal questions.

To summarize — over the course of six weeks, I went from no prior experience with this type of project to a working full-stack AI application. The system includes a custom legal dataset, a hybrid retrieval pipeline, LLM integration with grounding constraints, bilingual voice interaction, and a 3D avatar interface — all with documented and measured retrieval accuracy.

The skills I gained include data engineering, web scraping, NLP and embeddings, information retrieval, LLM integration, prompt engineering, evaluation methodology, backend development, and frontend development with React and Three.js.

Thank you.
