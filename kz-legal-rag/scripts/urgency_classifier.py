"""Urgency classification for incoming legal questions.

Assigns each question one of three levels — normal / sensitive / urgent —
plus a category slug describing the ongoing violation (if any). The
level drives how the avatar answers: normal = neutral information,
sensitive = neutral + open invitation for follow-up, urgent = advocate
mode (name the violation, three concrete steps, contacts).

Implementation is deliberately keyword-weighted rather than
LLM-based: fast, deterministic, cheap, and testable. Patterns are
tuned against real Kazakh legal-hotline complaints in both RU and KK.

Public surface:

    from urgency_classifier import classify_urgency
    r = classify_urgency("не платят зарплату уже 3 месяца", lang="ru")
    # → {"level": "urgent", "category": "unpaid_wages", "confidence": 0.85,
    #    "matched": ["не платят зарплату", "уже 3 месяца"]}
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

# ----------------------------------------------------------------------
# Pattern → (category, weight) tables. Weight sums drive confidence.
# Patterns are compiled once at import.
# ----------------------------------------------------------------------


@dataclass
class Pattern:
    rx: re.Pattern
    category: str
    weight: float


def _pat(regex: str, category: str, weight: float) -> Pattern:
    return Pattern(re.compile(regex, re.IGNORECASE), category, weight)


# Order inside each category doesn't matter — we sum weights.
_URGENT_RU: list[Pattern] = [
    # unpaid wages
    _pat(r"\bне\s+плат[яи]т\b.{0,20}\bзарплат", "unpaid_wages", 1.0),
    _pat(r"\bне\s+выплат(?:или|или|или мне|или нам)?\b.{0,20}\bзарплат", "unpaid_wages", 1.0),
    _pat(r"\bзадерж(?:ивают|ка)\b.{0,20}\b(?:зарплат|выплат)", "unpaid_wages", 0.8),
    _pat(r"\bдолг\s+по\s+зарплат", "unpaid_wages", 0.9),
    _pat(r"\bне\s+плат[яи]т\s+уже\b", "unpaid_wages", 0.8),
    _pat(r"\bзарплату\s+не\s+получил", "unpaid_wages", 0.9),

    # coerced resignation
    _pat(r"\bзаставля(?:ют|ет)\b.{0,40}\bзаявлени", "coerced_resignation", 1.0),
    _pat(r"\bзаставля(?:ют|ет)\b.{0,15}\b(?:уволиться|подписать|написать)", "coerced_resignation", 1.0),
    _pat(r"\bпринужда(?:ют|ет)\b.{0,20}(?:уволиться|подписать)", "coerced_resignation", 1.0),
    _pat(r"\bдав(?:ит|ят)\b.{0,20}(?:чтоб|чтобы)\s+уволил", "coerced_resignation", 0.9),
    _pat(r"\bпо\s+собственному\s+желанию\b.{0,40}(?:не\s+хочу|заставля|принужд)", "coerced_resignation", 1.0),

    # illegal dismissal
    _pat(r"\bуволили\b.{0,30}\b(?:без\s+причины|незаконно|пока\s+был\s+на\s+больничн)", "illegal_dismissal", 1.0),
    _pat(r"\bвыгн(?:али|ал|ала)\s+с\s+работы", "illegal_dismissal", 0.9),
    _pat(r"\bвыгоня(?:ют|ет)\s+с\s+работы", "illegal_dismissal", 0.9),
    _pat(r"\bсократили\b.{0,30}(?:без|незаконно)", "illegal_dismissal", 0.8),

    # domestic violence
    _pat(r"\bизби(?:л|ла|вает|вают)\b", "domestic_violence", 1.0),
    _pat(r"\bб[ьё]т\b.{0,30}(?:муж|жена|отец|мать|партн[её]р)", "domestic_violence", 1.0),
    _pat(r"\b(?:муж|партн[её]р)\s+угрожает\b", "domestic_violence", 1.0),
    _pat(r"\bдомашн(?:ее|его)\s+насил", "domestic_violence", 1.0),
    _pat(r"\bугрожает\s+уб(?:ить|ийством)", "domestic_violence", 1.0),
    _pat(r"\bне\s+могу\s+уйти\s+из\s+дом", "domestic_violence", 0.8),

    # arrest / detention
    _pat(r"\bзадержали\s+(?:полиц|в\s+отделен)", "arrest_detention", 1.0),
    _pat(r"\bарестовали\b", "arrest_detention", 0.9),
    _pat(r"\bне\s+выпуска(?:ют|ет)\b.{0,20}(?:из|отделен|участ)", "arrest_detention", 0.9),
    _pat(r"\bдержат\s+(?:в\s+)?(?:отделен|участке|СИЗО)", "arrest_detention", 0.9),

    # debt collection harassment
    _pat(r"\bколлектор(?:ы|а)\b.{0,30}(?:угрожа|звон|приход|стуч)", "debt_collection", 1.0),
    _pat(r"\bугрожа(?:ют|ет)\s+коллектор", "debt_collection", 1.0),

    # eviction
    _pat(r"\bвыгоня(?:ют|ет)\b.{0,20}(?:из\s+кварт|из\s+дом|со\s+съ[её]мн)", "eviction", 1.0),
    _pat(r"\bвыселя(?:ют|ет)\b", "eviction", 0.9),
    _pat(r"\bне\s+пуска(?:ют|ет)\s+домой\b", "eviction", 0.9),

    # consumer scam / fraud in progress
    _pat(r"\bмошенник(?:и|ов)\b.{0,30}(?:сняли|списали|забрали|перевели)", "consumer_scam", 1.0),
    _pat(r"\bсняли\s+деньги\s+с\s+карт", "consumer_scam", 1.0),
    _pat(r"\bукрали\s+деньги\s+со\s+счет", "consumer_scam", 1.0),
]

_URGENT_KK: list[Pattern] = [
    # unpaid wages
    _pat(r"\bжалақыны?\s+тө[лл]еме(?:йді|ген|д)", "unpaid_wages", 1.0),
    _pat(r"\bайлықт[ыи]\s+бермей(?:д|ген)", "unpaid_wages", 1.0),
    _pat(r"\bеңбекақыны\s+тө[лл]еме", "unpaid_wages", 1.0),
    # coerced resignation
    _pat(r"\bмәжбүрле(?:п|йді)\b.{0,25}(?:жаз|қол|шық)", "coerced_resignation", 1.0),
    _pat(r"\bкүштеп\s+жазд(?:ыр|ырды)", "coerced_resignation", 1.0),
    # illegal dismissal
    _pat(r"\bзаңсыз\s+жұмыстан\s+шығар", "illegal_dismissal", 1.0),
    _pat(r"\bнегізсіз\s+жұмыстан\s+шығар", "illegal_dismissal", 0.9),
    # domestic violence
    _pat(r"\bұр[ыи]п\s+жат", "domestic_violence", 1.0),
    _pat(r"\bкүш\s+қолданад", "domestic_violence", 1.0),
    _pat(r"\bқорқытад(?:ы|ы,)", "domestic_violence", 0.8),
    # arrest
    _pat(r"\bұстап\s+алды\b", "arrest_detention", 1.0),
    _pat(r"\bполиция\s+алып\s+кетті", "arrest_detention", 1.0),
]

# Sensitive: ongoing conflict but no immediate physical/financial danger
_SENSITIVE_RU: list[Pattern] = [
    _pat(r"\bхочу\s+подать\s+в\s+суд", "none", 0.9),
    _pat(r"\bподать\s+иск\b", "none", 0.8),
    _pat(r"\bнарушают\s+(?:мои\s+)?прав", "none", 0.9),
    _pat(r"\bобманули\b", "none", 0.9),
    _pat(r"\bне\s+соблюдают\s+договор", "none", 0.8),
    _pat(r"\bне\s+плат[яи]т\s+алимент", "none", 0.9),
    _pat(r"\bне\s+возвращают\s+долг", "none", 0.8),
    _pat(r"\bне\s+возвращают\s+залог", "none", 0.7),
]
_SENSITIVE_KK: list[Pattern] = [
    _pat(r"\bсотқа\s+беру\b", "none", 0.9),
    _pat(r"\bқұқық(?:ты[мыңн]|тарым)ды\s+бұзды", "none", 0.9),
    _pat(r"\bалдап\s+кетті", "none", 0.9),
    _pat(r"\bалимент\s+тө[лл]емей", "none", 0.9),
]

# Time-pressure markers — bump level by one step (normal→sensitive, sensitive→urgent).
_TIME_MARKERS_RU: list[re.Pattern] = [
    re.compile(r"\bсрочно\b", re.IGNORECASE),
    re.compile(r"\bсегодня\b", re.IGNORECASE),
    re.compile(r"\bпрямо\s+сейчас\b", re.IGNORECASE),
    re.compile(r"\bсейчас\s+это\s+происход", re.IGNORECASE),
    re.compile(r"\bзавтра\b.*(?:срок|конец|последн)", re.IGNORECASE),
    re.compile(r"\bуже\s+(?:\d+|один|два|три|четыре|пять|полгода|год)\s*(?:месяц|недел|дн)", re.IGNORECASE),
    re.compile(r"\b(?:месяц|неделю)\s+уже\b", re.IGNORECASE),
    re.compile(r"\bпочти\s+год\s+уже\b", re.IGNORECASE),
]
_TIME_MARKERS_KK: list[re.Pattern] = [
    re.compile(r"\bшұғыл\b", re.IGNORECASE),
    re.compile(r"\bбүгін\b", re.IGNORECASE),
    re.compile(r"\bқазір\b", re.IGNORECASE),
    re.compile(r"\bайдан\s+бері\b", re.IGNORECASE),
    re.compile(r"\bбірнеше\s+ай(?:дан)?\s+бері\b", re.IGNORECASE),
]


# ----------------------------------------------------------------------
# Public API
# ----------------------------------------------------------------------

def _score(text: str, patterns: Iterable[Pattern]) -> tuple[dict[str, float], list[str]]:
    """Return (category → total weight, list of matched pattern snippets)."""
    scores: dict[str, float] = {}
    matched: list[str] = []
    for p in patterns:
        m = p.rx.search(text)
        if m:
            scores[p.category] = scores.get(p.category, 0.0) + p.weight
            matched.append(m.group(0))
    return scores, matched


def _time_bump(text: str, patterns: Iterable[re.Pattern]) -> tuple[bool, list[str]]:
    matched: list[str] = []
    for rx in patterns:
        m = rx.search(text)
        if m:
            matched.append(m.group(0))
    return (len(matched) > 0, matched)


def classify_urgency(question: str, lang: str = "ru") -> dict:
    """Classify the question. `lang` is a hint; both RU and KK patterns run
    regardless (users mix languages)."""
    if not question:
        return {"level": "normal", "category": "none", "confidence": 0.0, "matched": []}

    urgent_scores_ru, m1 = _score(question, _URGENT_RU)
    urgent_scores_kk, m2 = _score(question, _URGENT_KK)
    urgent_scores: dict[str, float] = {}
    for k, v in urgent_scores_ru.items():
        urgent_scores[k] = urgent_scores.get(k, 0.0) + v
    for k, v in urgent_scores_kk.items():
        urgent_scores[k] = urgent_scores.get(k, 0.0) + v

    sensitive_scores_ru, s1 = _score(question, _SENSITIVE_RU)
    sensitive_scores_kk, s2 = _score(question, _SENSITIVE_KK)
    sensitive_hits = list(sensitive_scores_ru.values()) + list(sensitive_scores_kk.values())

    has_time, time_matches = _time_bump(question, _TIME_MARKERS_RU + _TIME_MARKERS_KK)

    matched_all = m1 + m2 + s1 + s2 + time_matches

    # Decide level
    if urgent_scores:
        # Pick highest-scoring urgent category
        cat = max(urgent_scores.items(), key=lambda kv: kv[1])[0]
        raw = urgent_scores[cat] + (0.2 if has_time else 0.0)
        conf = min(1.0, raw / 1.2)
        return {
            "level": "urgent",
            "category": cat,
            "confidence": round(conf, 2),
            "matched": matched_all,
        }

    if sensitive_hits:
        # Time marker on top of a "sensitive" hit → escalate to urgent (generic)
        if has_time and max(sensitive_hits) >= 0.9:
            return {
                "level": "urgent",
                "category": "none",
                "confidence": 0.55,
                "matched": matched_all,
            }
        conf = min(1.0, max(sensitive_hits) / 1.0)
        return {
            "level": "sensitive",
            "category": "none",
            "confidence": round(conf, 2),
            "matched": matched_all,
        }

    if has_time:
        return {
            "level": "sensitive",
            "category": "none",
            "confidence": 0.4,
            "matched": matched_all,
        }

    return {"level": "normal", "category": "none", "confidence": 0.0, "matched": []}


# ----------------------------------------------------------------------
# Prompt fragments per level (used by rag_server to build the response)
# ----------------------------------------------------------------------

URGENT_PROMPT_RU = """ВНИМАНИЕ: пользователь описывает нарушение своих прав, требующее срочных действий. Твой ответ должен строго следовать структуре:

1) Первый абзац — прямо назвать нарушение и статью закона, которая защищает пользователя (не "рекомендуется", а "по статье N Трудового кодекса это незаконно").
2) Второй абзац — ТРИ конкретных немедленных шага (что делать сегодня или на этой неделе). Каждый шаг — одно предложение, императив. Пример: "Напишите заявление в трудовую инспекцию до пятницы", "Позвоните 1414 сегодня", "Сохраните все переписки и платёжки как доказательства".
3) Третий абзац — контакты помощи: телефон Госинспекции труда 1414, бесплатная юридическая клиника (если знаешь по городу), сроки исковой давности если применимы.

НЕ используй расплывчатые формулировки типа "рекомендуется обратиться". Пиши прямо и в императиве. Никаких "может быть", "возможно", "как правило" — только конкретные действия."""

URGENT_PROMPT_KK = """НАЗАР АУДАРЫҢЫЗ: пайдаланушы құқығының бұзылуын сипаттап отыр, шұғыл әрекет қажет. Жауабың мына құрылымда болсын:

1) Бірінші абзац — бұзушылықты дәл атап, пайдаланушыны қорғайтын заң бабын көрсет ("ұсынылады" емес, "Еңбек кодексінің N-бабы бойынша бұл заңсыз").
2) Екінші абзац — ҮШ нақты шұғыл қадам (бүгін немесе осы аптада не істеу керек). Әр қадам — бір сөйлем, бұйрық рай. Мысал: "Бүгін 1414 нөміріне қоңырау шалыңыз", "Жұма күнге дейін еңбек инспекциясына арыз жазыңыз".
3) Үшінші абзац — көмек контактілері: Мемлекеттік еңбек инспекциясының 1414 нөмірі, тегін заң клиникалары, талап қою мерзімі.

Бұлдыр сөздер қолданба ("ұсынылады", "мүмкін"). Тек нақты әрекеттер, бұйрық рай."""

SENSITIVE_ADDENDUM_RU = "\n\nВ конце ответа обязательно добавь одну фразу: \"Если ситуация уже развивается, готова помочь с конкретными шагами — просто расскажи детали.\""

SENSITIVE_ADDENDUM_KK = "\n\nЖауаптың соңында мына сөйлемді міндетті түрде қос: \"Егер жағдай өршіп келе жатса, нақты қадамдармен көмектесуге дайынмын — тек егжей-тегжейлі айтыңыз.\""


def prompt_addendum(level: str, lang: str) -> str:
    """Return the extra system-prompt fragment for the given classification."""
    if level == "urgent":
        return URGENT_PROMPT_KK if lang == "kk" else URGENT_PROMPT_RU
    if level == "sensitive":
        return SENSITIVE_ADDENDUM_KK if lang == "kk" else SENSITIVE_ADDENDUM_RU
    return ""


if __name__ == "__main__":
    # Quick CLI smoke test.
    import sys
    q = " ".join(sys.argv[1:]) or "не платят зарплату уже 3 месяца"
    r = classify_urgency(q, "ru")
    print(f"question: {q}")
    print(f"→ {r}")
    print()
    add = prompt_addendum(r["level"], "ru")
    if add:
        print("prompt_addendum:")
        print(add)
