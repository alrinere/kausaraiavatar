"""End-to-end urgency test: for each canonical question, call /rag then
Groq with the same wire contract the frontend uses. Prints classification
and generated answer so we can eyeball tone changes.

Uses the same Groq key hardcoded in src/hooks/useChat.jsx so the test
mirrors the browser exactly. No extra secrets needed.
"""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

RAG_URL = "http://localhost:8000/rag"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_KEY = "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"
GROQ_MODEL = "llama-3.3-70b-versatile"


QUESTIONS = [
    ("Могут ли меня уволить во время больничного?", "normal"),
    ("Мне не платят зарплату уже 3 месяца, что делать", "urgent"),
    ("Начальник заставляет написать заявление по собственному желанию, я не хочу", "urgent"),
    ("Как зарегистрировать ИП", "normal"),
    ("Хочу подать в суд на бывшего мужа за неуплату алиментов", "sensitive"),
]


def http_post(url: str, payload: dict, headers: dict | None = None, timeout: int = 60) -> dict:
    body = json.dumps(payload).encode("utf-8")
    h = {"Content-Type": "application/json"}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, data=body, headers=h, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def detect_lang(text: str) -> str:
    for ch in "әғқңөұүһі":
        if ch in text.lower():
            return "kk"
    return "ru"


def build_system_prompt(lang: str, ctx: str, urgency: dict, addendum: str) -> str:
    if lang == "kk":
        grounded = f"""Сен Қазақстан Республикасының заңнамасы бойынша сұрақтарға жауап беретін заңгер-ассистентсің.

ТІЛ ЕРЕЖЕСІ: Пайдаланушының сұрағы ҚАЗАҚ тілінде. Жауабыңды ТЕК ҚАЗАҚ тілінде бер.

Контекст:
{ctx}

ЕРЕЖЕЛЕР:
1. Тек жоғарыдағы Контексті пайдалан.
2. Жауабыңда қандай заңның қандай бабы негіз болғанын атап көрсет.
3. Егер жауап Контексте болмаса — "Берілген заң мәтіндерінде бұл сұраққа жауап жоқ."
4. Өз біліміңді ҚОЛДАНБА."""
    else:
        grounded = f"""Ты юридический ассистент по законодательству Республики Казахстан.

ПРАВИЛО ЯЗЫКА: Вопрос на РУССКОМ. Отвечай ТОЛЬКО на РУССКОМ.

Контекст:
{ctx}

ПРАВИЛА:
1. Отвечай ТОЛЬКО на основе Контекста выше.
2. В ответе назови конкретную статью закона.
3. Если ответа в Контексте нет — "В предоставленных статьях закона нет ответа на этот вопрос."
4. НЕ используй общие знания."""

    if urgency["level"] == "urgent" and addendum:
        return addendum + "\n\n---\n\n" + grounded
    if urgency["level"] == "sensitive" and addendum:
        return grounded + addendum
    return grounded


def call_groq(system_prompt: str, question: str, urgent: bool) -> str:
    hinted = question if urgent else question + " (2 предложения)"
    body = {
        "model": GROQ_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": hinted},
        ],
        "max_tokens": 700 if urgent else 300,
        "temperature": 0.1,
    }
    data = http_post(GROQ_URL, body, headers={"Authorization": f"Bearer {GROQ_KEY}"}, timeout=60)
    text = data["choices"][0]["message"]["content"]
    # Strip <think> tags if any
    import re
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()
    return text


def main() -> int:
    print("Probing RAG server …", file=sys.stderr)
    try:
        health = urllib.request.urlopen("http://localhost:8000/health", timeout=5).read()
        print("RAG:", json.loads(health), file=sys.stderr)
    except Exception as exc:
        print(f"[error] RAG server not reachable: {exc}", file=sys.stderr)
        return 1

    for i, (q, expected) in enumerate(QUESTIONS, 1):
        print("\n" + "=" * 88)
        print(f"[{i}/{len(QUESTIONS)}] Q: {q}")
        print("=" * 88)

        t0 = time.time()
        rag = http_post(RAG_URL, {"question": q, "n_results": 5})
        urgency = rag.get("urgency", {})
        addendum = rag.get("prompt_addendum", "")
        lang = rag.get("detected_lang", "ru")

        status = "✓" if urgency.get("level") == expected else "✗"
        print(f"  classification: {status} expected={expected}  got={urgency.get('level')}  "
              f"cat={urgency.get('category')}  conf={urgency.get('confidence')}")
        print(f"  retrieved:      {len(rag.get('citations', []))} chunks in {rag.get('elapsed_ms')} ms")
        print(f"  detected_lang:  {lang}")
        print()

        # Show top-3 citations for context
        for j, c in enumerate(rag.get("citations", [])[:3], 1):
            print(f"    [{j}] {c.get('law_name')}  ст.{c.get('article_num')}  ({c.get('lang')})")

        # Generate answer via Groq
        print()
        print("  → generating answer …")
        try:
            system_prompt = build_system_prompt(lang, rag.get("context", ""), urgency, addendum)
            answer = call_groq(system_prompt, q, urgent=(urgency.get("level") == "urgent"))
        except Exception as exc:
            print(f"  [Groq error] {exc}")
            continue

        elapsed = time.time() - t0
        print(f"  ({elapsed:.1f}s total)")
        print()
        print("  ANSWER:")
        for line in answer.split("\n"):
            print(f"    {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
