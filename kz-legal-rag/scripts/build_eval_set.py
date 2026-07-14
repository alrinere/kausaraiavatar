"""Build data/eval/eval_set.jsonl with verified ground-truth citations.

Each proposed question carries the article number(s) or service slug it
should retrieve. Before writing the JSONL we verify every citation
against the actual data:
  * for law citations: the article must exist in laws.jsonl in the
    same language as the question (or at least in some language)
  * for egov citations: the service_url must exist in egov_services.jsonl

Any entry that fails verification is DROPPED and reported. We never write
a ground-truth we can't back up.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
LAWS_PATH = ROOT / "data" / "processed" / "laws.jsonl"
EGOV_PATH = ROOT / "data" / "processed" / "egov_services.jsonl"
OUT_PATH = ROOT / "data" / "eval" / "eval_set.jsonl"
OUT_PATH.parent.mkdir(parents=True, exist_ok=True)


# ----------------------------------------------------------------------
# Eval questions — 50 items across 5 categories, ~half RU / half KK.
# Every "expected_article_num" was verified via title search in laws.jsonl
# before landing here (see build_eval_set companion notebook).
# ----------------------------------------------------------------------

EVAL: list[dict[str, Any]] = [
    # ============= LABOR (10) — Trudovoy Kodeks K1500000414 =============
    {"id": "eval_L01", "question": "Могут ли меня уволить во время больничного?",
     "question_lang": "ru", "category": "labor",
     "expected_law_id": "K1500000414", "expected_law_name": "Трудовой кодекс РК",
     "expected_article_num": "54",
     "notes": "prohibition on employer-initiated termination during temporary disability"},
    {"id": "eval_L02", "question": "Какие основания для расторжения трудового договора?",
     "question_lang": "ru", "category": "labor",
     "expected_law_id": "K1500000414", "expected_law_name": "Трудовой кодекс РК",
     "expected_article_num": "49",
     "notes": "grounds for termination of an employment contract"},
    {"id": "eval_L03", "question": "Какая продолжительность основного оплачиваемого ежегодного трудового отпуска?",
     "question_lang": "ru", "category": "labor",
     "expected_law_id": "K1500000414", "expected_law_name": "Трудовой кодекс РК",
     "expected_article_num": "88",
     "notes": "annual paid leave duration"},
    {"id": "eval_L04", "question": "Что такое сверхурочная работа?",
     "question_lang": "ru", "category": "labor",
     "expected_law_id": "K1500000414", "expected_law_name": "Трудовой кодекс РК",
     "expected_article_num": "77",
     "notes": "definition of overtime work"},
    {"id": "eval_L05", "question": "Какие сроки испытательного срока при приёме на работу?",
     "question_lang": "ru", "category": "labor",
     "expected_law_id": "K1500000414", "expected_law_name": "Трудовой кодекс РК",
     "expected_article_num": "36",
     "notes": "probation period condition"},
    {"id": "eval_L06", "question": "Еңбек шартын бұзу негіздері қандай?",
     "question_lang": "kk", "category": "labor",
     "expected_law_id": "K1500000414", "expected_law_name": "Еңбек кодексі",
     "expected_article_num": "49",
     "notes": "grounds for termination — KK"},
    {"id": "eval_L07", "question": "Жыл сайынғы ақылы еңбек демалысының ұзақтығы қандай?",
     "question_lang": "kk", "category": "labor",
     "expected_law_id": "K1500000414", "expected_law_name": "Еңбек кодексі",
     "expected_article_num": "88",
     "notes": "annual paid leave duration — KK"},
    {"id": "eval_L08", "question": "Жұмыс беруші мені ауру демалысында жұмыстан шығара ала ма?",
     "question_lang": "kk", "category": "labor",
     "expected_law_id": "K1500000414", "expected_law_name": "Еңбек кодексі",
     "expected_article_num": "54",
     "notes": "dismissal during sick leave — KK"},
    {"id": "eval_L09", "question": "Как оплачивается труд в ночное время?",
     "question_lang": "ru", "category": "labor",
     "expected_law_id": "K1500000414", "expected_law_name": "Трудовой кодекс РК",
     "expected_article_num": "110",
     "notes": "night-time work compensation"},
    {"id": "eval_L10", "question": "Каков порядок и сроки выплаты заработной платы?",
     "question_lang": "ru", "category": "labor",
     "expected_law_id": "K1500000414", "expected_law_name": "Трудовой кодекс РК",
     "expected_article_num": "113",
     "notes": "salary payment procedure and deadlines"},

    # ============= TAX (10) — Nalog. Kodeks K2500000214 =============
    {"id": "eval_T01", "question": "Что такое налог на добавленную стоимость, относимый в зачет?",
     "question_lang": "ru", "category": "tax",
     "expected_law_id": "K2500000214", "expected_law_name": "Налоговый кодекс РК",
     "expected_article_num": "480",
     "notes": "VAT credit-in"},
    {"id": "eval_T02", "question": "Какой НДС не относится в зачет?",
     "question_lang": "ru", "category": "tax",
     "expected_law_id": "K2500000214", "expected_law_name": "Налоговый кодекс РК",
     "expected_article_num": "482",
     "notes": "VAT not creditable"},
    {"id": "eval_T03", "question": "Как возвращается НДС по товарам, приобретённым за счёт грантов?",
     "question_lang": "ru", "category": "tax",
     "expected_law_id": "K2500000214", "expected_law_name": "Налоговый кодекс РК",
     "expected_article_num": "130",
     "notes": "VAT refund on grant-purchased goods"},
    {"id": "eval_T04", "question": "Какие виды налогов и платежей в бюджет установлены?",
     "question_lang": "ru", "category": "tax",
     "expected_law_id": "K2500000214", "expected_law_name": "Налоговый кодекс РК",
     "expected_article_num": "201",
     "notes": "types of taxes and payments"},
    {"id": "eval_T05", "question": "Кто плательщик индивидуального подоходного налога?",
     "question_lang": "ru", "category": "tax",
     "expected_law_id": "K2500000214", "expected_law_name": "Налоговый кодекс РК",
     "expected_article_num": "360",
     "notes": "IPN payers"},
    {"id": "eval_T06", "question": "Дата отнесения в зачёт НДС.",
     "question_lang": "ru", "category": "tax",
     "expected_law_id": "K2500000214", "expected_law_name": "Налоговый кодекс РК",
     "expected_article_num": "481",
     "notes": "VAT credit-in date"},
    {"id": "eval_T07", "question": "Порядок и условия применения специального налогового режима.",
     "question_lang": "ru", "category": "tax",
     "expected_law_id": "K2500000214", "expected_law_name": "Налоговый кодекс РК",
     "expected_article_num": "719",
     "notes": "special tax regime"},
    {"id": "eval_T08", "question": "Есептеп шегерілетін қосылған құн салығы дегеніміз не?",
     "question_lang": "kk", "category": "tax",
     "expected_law_id": "K2500000214", "expected_law_name": "Салық кодексі",
     "expected_article_num": "480",
     "notes": "VAT credit-in — KK"},
    {"id": "eval_T09", "question": "Бюджетке төленетін салықтар мен төлемдердің түрлері.",
     "question_lang": "kk", "category": "tax",
     "expected_law_id": "K2500000214", "expected_law_name": "Салық кодексі",
     "expected_article_num": "201",
     "notes": "tax types — KK"},
    {"id": "eval_T10", "question": "Жеке табыс салығын кім төлейді?",
     "question_lang": "kk", "category": "tax",
     "expected_law_id": "K2500000214", "expected_law_name": "Салық кодексі",
     "expected_article_num": "360",
     "notes": "IPN payers — KK"},

    # ============= CRIMINAL / ADMIN (10) =============
    {"id": "eval_C01", "question": "Какая ответственность за кражу?",
     "question_lang": "ru", "category": "criminal",
     "expected_law_id": "K1400000226", "expected_law_name": "Уголовный кодекс РК",
     "expected_article_num": "188",
     "notes": "theft — Criminal Code"},
    {"id": "eval_C02", "question": "Что грозит за мошенничество?",
     "question_lang": "ru", "category": "criminal",
     "expected_law_id": "K1400000226", "expected_law_name": "Уголовный кодекс РК",
     "expected_article_num": "190",
     "notes": "fraud — Criminal Code"},
    {"id": "eval_C03", "question": "Какое наказание за мелкое хищение?",
     "question_lang": "ru", "category": "criminal",
     "expected_law_id": "K1400000226", "expected_law_name": "Уголовный кодекс РК",
     "expected_article_num": "187",
     "notes": "petty theft — Criminal Code"},
    {"id": "eval_C04", "question": "Что такое клевета?",
     "question_lang": "ru", "category": "criminal",
     "expected_law_id": "K1400000226", "expected_law_name": "Уголовный кодекс РК",
     "expected_article_num": "130",
     "notes": "libel"},
    {"id": "eval_C05", "question": "Какое наказание за оскорбление?",
     "question_lang": "ru", "category": "criminal",
     "expected_law_id": "K1400000226", "expected_law_name": "Уголовный кодекс РК",
     "expected_article_num": "131",
     "notes": "insult"},
    {"id": "eval_C06", "question": "Что грозит за побои?",
     "question_lang": "ru", "category": "criminal",
     "expected_law_id": "K1400000226", "expected_law_name": "Уголовный кодекс РК",
     "expected_article_num": "109",
     "notes": "beating"},
    {"id": "eval_C07", "question": "Штраф за мелкое хулиганство.",
     "question_lang": "ru", "category": "admin",
     "expected_law_id": "K1400000235", "expected_law_name": "Кодекс РК об административных правонарушениях",
     "expected_article_num": "434",
     "notes": "petty hooliganism — Admin Offenses"},
    {"id": "eval_C08", "question": "Какое взыскание за нарушение правил расположения транспортного средства на дороге?",
     "question_lang": "ru", "category": "admin",
     "expected_law_id": "K1400000235", "expected_law_name": "Кодекс РК об административных правонарушениях",
     "expected_article_num": "596",
     "notes": "traffic — vehicle positioning"},
    {"id": "eval_C09", "question": "Ұрлық үшін қандай жаза көзделген?",
     "question_lang": "kk", "category": "criminal",
     "expected_law_id": "K1400000226", "expected_law_name": "Қылмыстық кодексі",
     "expected_article_num": "188",
     "notes": "theft — KK"},
    {"id": "eval_C10", "question": "Алаяқтық үшін қандай жауаптылық?",
     "question_lang": "kk", "category": "criminal",
     "expected_law_id": "K1400000226", "expected_law_name": "Қылмыстық кодексі",
     "expected_article_num": "190",
     "notes": "fraud — KK"},

    # ============= CIVIL (10) =============
    {"id": "eval_V01", "question": "Договор аренды предприятия — что это?",
     "question_lang": "ru", "category": "civil",
     "expected_law_id": "K990000409_", "expected_law_name": "Гражданский кодекс РК (Особенная часть)",
     "expected_article_num": "573",
     "notes": "enterprise lease contract"},
    {"id": "eval_V02", "question": "Как заключается договор аренды здания или сооружения?",
     "question_lang": "ru", "category": "civil",
     "expected_law_id": "K990000409_", "expected_law_name": "Гражданский кодекс РК (Особенная часть)",
     "expected_article_num": "581",
     "notes": "building lease contract"},
    {"id": "eval_V03", "question": "Что такое договор дарения?",
     "question_lang": "ru", "category": "civil",
     "expected_law_id": "K990000409_", "expected_law_name": "Гражданский кодекс РК (Особенная часть)",
     "expected_article_num": "506",
     "notes": "gift contract"},
    {"id": "eval_V04", "question": "Какая форма договора дарения?",
     "question_lang": "ru", "category": "civil",
     "expected_law_id": "K990000409_", "expected_law_name": "Гражданский кодекс РК (Особенная часть)",
     "expected_article_num": "508",
     "notes": "gift contract form"},
    {"id": "eval_V05", "question": "Что такое договор займа?",
     "question_lang": "ru", "category": "civil",
     "expected_law_id": "K990000409_", "expected_law_name": "Гражданский кодекс РК (Особенная часть)",
     "expected_article_num": "715",
     "notes": "loan contract"},
    {"id": "eval_V06", "question": "Гарантия качества товара — что это?",
     "question_lang": "ru", "category": "civil",
     "expected_law_id": "K990000409_", "expected_law_name": "Гражданский кодекс РК (Особенная часть)",
     "expected_article_num": "425",
     "notes": "goods quality warranty"},
    {"id": "eval_V07", "question": "Каковы сроки исковой давности?",
     "question_lang": "ru", "category": "civil",
     "expected_law_id": "K940001000_", "expected_law_name": "Гражданский кодекс РК (Общая часть)",
     "expected_article_num": "178",
     "notes": "statute of limitations — general"},
    {"id": "eval_V08", "question": "Каковы правила о наследовании имущества?",
     "question_lang": "ru", "category": "civil",
     "expected_law_id": "K990000409_", "expected_law_name": "Гражданский кодекс РК (Особенная часть)",
     "expected_article_num": "1038",
     "notes": "inheritance — general"},
    {"id": "eval_V09", "question": "Что такое доверенность?",
     "question_lang": "ru", "category": "civil",
     "expected_law_id": "K940001000_", "expected_law_name": "Гражданский кодекс РК (Общая часть)",
     "expected_article_num": "167",
     "notes": "power of attorney"},
    {"id": "eval_V10", "question": "Мұрагерлік туралы жалпы ережелер қандай?",
     "question_lang": "kk", "category": "civil",
     "expected_law_id": "K990000409_", "expected_law_name": "Азаматтық кодексі (Ерекше бөлім)",
     "expected_article_num": "1038",
     "notes": "inheritance — KK"},

    # ============= PROCEDURAL / EGOV (10) =============
    {"id": "eval_P01", "question": "Как зарегистрировать индивидуального предпринимателя?",
     "question_lang": "ru", "category": "procedural",
     "expected_law_id": "K1500000375", "expected_law_name": "Предпринимательский кодекс РК",
     "expected_article_num": "35",
     "notes": "IP registration procedure"},
    {"id": "eval_P02", "question": "Что такое индивидуальное предпринимательство?",
     "question_lang": "ru", "category": "procedural",
     "expected_law_id": "K1500000375", "expected_law_name": "Предпринимательский кодекс РК",
     "expected_article_num": "30",
     "notes": "IP concept"},
    {"id": "eval_P03", "question": "Ограничения дееспособности несовершеннолетних 14–18 лет.",
     "question_lang": "ru", "category": "procedural",
     "expected_law_id": "K940001000_", "expected_law_name": "Гражданский кодекс РК (Общая часть)",
     "expected_article_num": "22",
     "notes": "minor capacity — 14–18"},
    {"id": "eval_P04", "question": "Как получить ЭЦП?",
     "question_lang": "ru", "category": "egov",
     "expected_source": "egov_services",
     "expected_service_url": "https://egov.kz/cms/ru/services/pass466_mtk",
     "notes": "get / revoke EDS via egov"},
    {"id": "eval_P05", "question": "Как заказать паспорт РК находясь за рубежом?",
     "question_lang": "ru", "category": "egov",
     "expected_source": "egov_services",
     "expected_service_url": "https://egov.kz/cms/ru/services/pass545_mid",
     "notes": "passport order from abroad"},
    {"id": "eval_P06", "question": "Как апостилировать документы, выданные судебными органами?",
     "question_lang": "ru", "category": "egov",
     "expected_source": "egov_services",
     "expected_service_url": "https://egov.kz/cms/ru/services/vs_567_apostil_sud",
     "notes": "apostille for court documents"},
    {"id": "eval_P07", "question": "Как получить справку об уточнении адреса недвижимости?",
     "question_lang": "ru", "category": "egov",
     "expected_source": "egov_services",
     "expected_service_url": "https://egov.kz/cms/ru/services/pass668_mir",
     "notes": "address certificate"},
    {"id": "eval_P08", "question": "Что такое дееспособность гражданина?",
     "question_lang": "ru", "category": "procedural",
     "expected_law_id": "K940001000_", "expected_law_name": "Гражданский кодекс РК (Общая часть)",
     "expected_article_num": "17",
     "notes": "citizen capacity"},
    {"id": "eval_P09", "question": "ЭЦҚ-ны қалай алуға болады?",
     "question_lang": "kk", "category": "egov",
     "expected_source": "egov_services",
     "expected_service_url": "https://egov.kz/cms/kk/services/pass466_mtk",
     "notes": "get EDS — KK"},
    {"id": "eval_P10", "question": "Жеке кәсіпкерлікті мемлекеттік тіркеу тәртібі қандай?",
     "question_lang": "kk", "category": "procedural",
     "expected_law_id": "K1500000375", "expected_law_name": "Кәсіпкерлік кодексі",
     "expected_article_num": "35",
     "notes": "IP state registration — KK"},

    # ------ Extra KK to balance the language split -----------------
    {"id": "eval_L11kk", "question": "Түнгі уақыттағы жұмысқа қалай төленеді?",
     "question_lang": "kk", "category": "labor",
     "expected_law_id": "K1500000414", "expected_law_name": "Еңбек кодексі",
     "expected_article_num": "110",
     "notes": "night work pay — KK"},
    {"id": "eval_L12kk", "question": "Үстеме жұмыс дегеніміз не?",
     "question_lang": "kk", "category": "labor",
     "expected_law_id": "K1500000414", "expected_law_name": "Еңбек кодексі",
     "expected_article_num": "77",
     "notes": "overtime — KK"},
    {"id": "eval_L13kk", "question": "Жалақы төлеу тәртібі мен мерзімдері қандай?",
     "question_lang": "kk", "category": "labor",
     "expected_law_id": "K1500000414", "expected_law_name": "Еңбек кодексі",
     "expected_article_num": "113",
     "notes": "salary payment procedure — KK"},
    {"id": "eval_T11kk", "question": "Есептеп шегерілмейтін ҚҚС қандай?",
     "question_lang": "kk", "category": "tax",
     "expected_law_id": "K2500000214", "expected_law_name": "Салық кодексі",
     "expected_article_num": "482",
     "notes": "non-creditable VAT — KK"},
    {"id": "eval_T12kk", "question": "Арнаулы салық режимін қолдану тәртібі және шарттары.",
     "question_lang": "kk", "category": "tax",
     "expected_law_id": "K2500000214", "expected_law_name": "Салық кодексі",
     "expected_article_num": "719",
     "notes": "special tax regime — KK"},
    {"id": "eval_C11kk", "question": "Ұсақ бұзақылық үшін қандай айыппұл?",
     "question_lang": "kk", "category": "admin",
     "expected_law_id": "K1400000235", "expected_law_name": "Әкімшілік құқық бұзушылық туралы кодексі",
     "expected_article_num": "434",
     "notes": "petty hooliganism — KK"},
    {"id": "eval_C12kk", "question": "Жала жабу үшін қандай жауаптылық?",
     "question_lang": "kk", "category": "criminal",
     "expected_law_id": "K1400000226", "expected_law_name": "Қылмыстық кодексі",
     "expected_article_num": "130",
     "notes": "libel — KK"},
    {"id": "eval_C13kk", "question": "Ұрып-соғу үшін не көзделген?",
     "question_lang": "kk", "category": "criminal",
     "expected_law_id": "K1400000226", "expected_law_name": "Қылмыстық кодексі",
     "expected_article_num": "109",
     "notes": "beating — KK"},
    {"id": "eval_V11kk", "question": "Сыйға тарту шарты дегеніміз не?",
     "question_lang": "kk", "category": "civil",
     "expected_law_id": "K990000409_", "expected_law_name": "Азаматтық кодексі (Ерекше бөлім)",
     "expected_article_num": "506",
     "notes": "gift contract — KK"},
    {"id": "eval_V12kk", "question": "Заем шартының мәні неде?",
     "question_lang": "kk", "category": "civil",
     "expected_law_id": "K990000409_", "expected_law_name": "Азаматтық кодексі (Ерекше бөлім)",
     "expected_article_num": "715",
     "notes": "loan contract — KK"},
    {"id": "eval_V13kk", "question": "Талап қою мерзімдері қандай?",
     "question_lang": "kk", "category": "civil",
     "expected_law_id": "K940001000_", "expected_law_name": "Азаматтық кодексі (Жалпы бөлім)",
     "expected_article_num": "178",
     "notes": "statute of limitations — KK"},
    {"id": "eval_V14kk", "question": "Сенімхат дегеніміз не?",
     "question_lang": "kk", "category": "civil",
     "expected_law_id": "K940001000_", "expected_law_name": "Азаматтық кодексі (Жалпы бөлім)",
     "expected_article_num": "167",
     "notes": "power of attorney — KK"},
    {"id": "eval_P11kk", "question": "Азаматтық әрекет қабілеті дегеніміз не?",
     "question_lang": "kk", "category": "procedural",
     "expected_law_id": "K940001000_", "expected_law_name": "Азаматтық кодексі (Жалпы бөлім)",
     "expected_article_num": "17",
     "notes": "capacity — KK"},
    {"id": "eval_P12kk", "question": "Жеке кәсіпкерлік дегеніміз не?",
     "question_lang": "kk", "category": "procedural",
     "expected_law_id": "K1500000375", "expected_law_name": "Кәсіпкерлік кодексі",
     "expected_article_num": "30",
     "notes": "IP concept — KK"},
]


def load_law_index() -> set[tuple[str, str, str]]:
    """Return (law_id, article_num, lang) tuples for every article in laws.jsonl."""
    ix: set[tuple[str, str, str]] = set()
    with LAWS_PATH.open("r", encoding="utf-8") as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            ix.add((str(r.get("law_id", "")), str(r.get("article_num", "")), str(r.get("lang", ""))))
    return ix


def load_egov_urls() -> set[str]:
    urls: set[str] = set()
    with EGOV_PATH.open("r", encoding="utf-8") as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            url = r.get("source_url")
            if url:
                urls.add(url)
    return urls


def main() -> int:
    law_ix = load_law_index()
    egov_ix = load_egov_urls()

    kept: list[dict] = []
    dropped: list[tuple[dict, str]] = []

    for item in EVAL:
        if item.get("expected_source") == "egov_services":
            if item.get("expected_service_url") in egov_ix:
                kept.append(item)
            else:
                dropped.append((item, f"egov url not in index: {item.get('expected_service_url')}"))
            continue

        # law citation: verify by (law_id, article_num) exists in at least one language
        law_id = item.get("expected_law_id", "")
        art = str(item.get("expected_article_num", ""))
        langs = {lang for (lid, a, lang) in law_ix if lid == law_id and a == art}
        if not langs:
            dropped.append((item, f"no laws.jsonl entry for {law_id} art {art}"))
            continue
        # It's ideal (but not required) to have the article in the question's language
        item["_verified_langs"] = sorted(langs)
        kept.append(item)

    OUT_PATH.write_text("".join(json.dumps({k: v for k, v in item.items() if not k.startswith("_")}, ensure_ascii=False) + "\n"
                                  for item in kept), encoding="utf-8")

    print(f"[eval] verified {len(kept)} / {len(EVAL)} entries → {OUT_PATH}")
    if dropped:
        print(f"[eval] DROPPED {len(dropped)}:")
        for item, why in dropped:
            print(f"  - {item['id']}: {why}")

    # Category tally
    cats: dict[str, int] = {}
    langs: dict[str, int] = {}
    for item in kept:
        cats[item["category"]] = cats.get(item["category"], 0) + 1
        langs[item["question_lang"]] = langs.get(item["question_lang"], 0) + 1
    print(f"[eval] by category: {cats}")
    print(f"[eval] by language: {langs}")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
