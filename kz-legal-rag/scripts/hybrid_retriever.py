"""Hybrid retriever: BM25 + dense vector + article-number boost, fused via RRF.

Rationale (see README, "Retrieval architecture"): pure vector search over
`multilingual-e5-base` misses the exact binding law article when several
semantically-adjacent articles share vocabulary. BM25 catches the lexical
signal (e.g. "нетрудоспособности" verbatim) that dense embeddings blur.
A tiny article-number extractor gives an instant-win path for queries
like "статья 54 …" — the correct chunk is included unconditionally.

Public surface:

    from hybrid_retriever import HybridRetriever, load_bm25, tokenize
    retriever = HybridRetriever(collection, bm25_pack, embed_query_fn)
    hits = retriever.retrieve("могут ли меня уволить …", top_k=5, lang="ru")

`hits` is a list of dicts with the same fields the frontend and ask.py
already print: `document`, `metadata`, `distance` (from vector; None for
BM25-only), plus `fused_score`, `bm25_score`, `boosted`.
"""

from __future__ import annotations

import pickle
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

try:
    import numpy as np
except ImportError as exc:  # pragma: no cover
    raise SystemExit("numpy required for hybrid_retriever; install via requirements.txt") from exc


# ----- Tokenization ------------------------------------------------------
# Cyrillic/Latin word matcher. NO stemming: Kazakh agglutination breaks
# generic stemmers, and Russian legal terms need to match exactly
# ("нетрудоспособности" ↔ "нетрудоспособности", not "нетрудоспособность").
_TOKEN_RE = re.compile(r"[A-Za-zА-Яа-яЁёӘәҒғҚқҢңӨөҰұҮүҺһІі]+", re.UNICODE)


def tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


# ----- Legal-term query expansion ----------------------------------------
# Colloquial-to-legal token map. Applied to BM25 queries only (dense
# embeddings already handle synonymy). Kept small and focused: every
# entry maps ONE surface form seen in real user queries to the exact
# legal-code vocabulary the article body uses. Do NOT add generic pairs
# like "жұмыс" → "еңбек" — they matter everywhere and dilute BM25.
_SYNONYMS_RU: dict[str, tuple[str, ...]] = {
    # firing terminology
    "уволить":     ("расторжение", "расторжения", "прекращение", "инициативе", "работодателя"),
    "уволен":      ("расторжение", "расторжения", "прекращение", "инициативе", "работодателя"),
    "увольнение":  ("расторжение", "расторжения", "прекращение", "инициативе"),
    "увольнения":  ("расторжение", "расторжения", "прекращение", "инициативе"),
    "уволят":      ("расторжение", "прекращение", "инициативе", "работодателя"),
    # sick leave terminology
    "больничный":  ("нетрудоспособности", "нетрудоспособность"),
    "больничного": ("нетрудоспособности", "нетрудоспособность"),
    "больничном":  ("нетрудоспособности", "нетрудоспособность"),
    "болезни":     ("нетрудоспособности", "нетрудоспособность"),
    # maternity / parental
    "декрет":      ("беременности", "родам", "отпуск"),
    "декрете":     ("беременности", "родам", "отпуск"),
    # pay
    "зарплата":    ("оплата", "заработная", "плата"),
    "зарплаты":    ("оплата", "заработная", "плата"),
    "зарплату":    ("оплата", "заработная", "плата"),
    # penalties
    "штраф":       ("штрафа", "штрафом", "административный"),
    "тюрьма":      ("лишение", "свободы"),
    "тюрьме":      ("лишение", "свободы"),
}
_SYNONYMS_KK: dict[str, tuple[str, ...]] = {
    # sick / disability
    "ауру":            ("қабілетсіздігі", "нетрудоспособность"),
    "ауырған":         ("қабілетсіздігі", "нетрудоспособность"),
    "ауырғанда":       ("қабілетсіздігі", "нетрудоспособность"),
    # firing (all inflected forms of "жұмыстан шығару")
    "шығара":          ("бұзу", "бұзуға", "тоқтату"),
    "шығару":          ("бұзу", "бұзуға", "тоқтату"),
    "шығарылу":        ("бұзу", "бұзуға", "тоқтату"),
    "жұмыстан":        ("еңбек", "шартын", "бұзу"),
    # sick leave / vacation forms
    "демалысында":     ("демалыста", "демалыс"),
    "демалысымен":     ("демалыста", "демалыс"),
    # employer inflection variants
    "беруші":          ("берушінің", "бастамасы"),
}


def expand_tokens(tokens: list[str]) -> list[str]:
    """Return original tokens + curated legal-synonym expansions.

    Duplicates are allowed on purpose — BM25 weights terms by TF and a
    repeated term contributes proportionally more score, which helps
    when the expanded term is the discriminating one.
    """
    out: list[str] = list(tokens)
    for t in tokens:
        for extra in _SYNONYMS_RU.get(t, ()):
            out.append(extra)
        for extra in _SYNONYMS_KK.get(t, ()):
            out.append(extra)
    return out


# ----- Article-number extraction ----------------------------------------
# Matches: "статья 54", "ст. 54", "ст 54", "статьи 54", "статьей 54",
# "статьёй 54", "N-бап", "N-бабы", "N-бабына" (with optional "-N" suffix
# like "826-5").
_ART_RE_RU = re.compile(
    r"(?:стать[еийяё]{1,3}|ст\.|\bст\b)\s*\.?\s*(?P<num>\d+(?:-\d+)?)",
    re.IGNORECASE,
)
_ART_RE_KK = re.compile(
    r"(?P<num>\d+(?:-\d+)?)\s*-?\s*бап",
    re.IGNORECASE,
)


def extract_article_nums(query: str) -> list[str]:
    """Return article numbers referenced explicitly in the query, order preserved."""
    seen: set[str] = set()
    out: list[str] = []
    for rx in (_ART_RE_RU, _ART_RE_KK):
        for m in rx.finditer(query):
            n = m.group("num")
            if n and n not in seen:
                seen.add(n)
                out.append(n)
    return out


# Code-name hints — restrict article-number boost to a specific law when
# the query names it. Keys are lowercased substrings we look for in the
# query text; values are law_id prefixes that identify the law.
_CODE_HINTS: dict[str, str] = {
    "трудового кодекс":       "K1500000414",  # Labor Code
    "трудовой кодекс":        "K1500000414",
    "трудовому кодекс":       "K1500000414",
    "еңбек кодекс":           "K1500000414",
    "уголовного кодекс":      "K1400000226",  # Criminal Code
    "уголовный кодекс":       "K1400000226",
    "қылмыстық кодекс":       "K1400000226",
    "гражданского кодекс":    "K940001000_",
    "гражданский кодекс":     "K940001000_",
    "азаматтық кодекс":       "K940001000_",
    "гражданского процессуального": "K1500000377",
    "гражданский процессуальный":   "K1500000377",
    "налогового кодекс":      "K2500000214",
    "налоговый кодекс":       "K2500000214",
    "салық кодекс":           "K2500000214",
    "административных правонарушен":  "K1400000235",
    "административные правонарушен": "K1400000235",
    "әкімшілік құқық бұзушылық":     "K1400000235",
    "предпринимательск":      "K1500000375",
    "кәсіпкерлік":            "K1500000375",
    "социальн":               "K2300000224",
    "әлеуметтік":             "K2300000224",
    "цифров":                 "K2600000255",
    "цифрлық":                "K2600000255",
    "государственных закупках": "Z2400000106",
    "мемлекеттік сатып":       "Z2400000106",
}


def detect_code_hint(query: str) -> str | None:
    """Return a law_id if the query text names a specific code, else None."""
    ql = query.lower()
    for phrase, law_id in _CODE_HINTS.items():
        if phrase in ql:
            return law_id
    return None


# ----- BM25 pack loading ------------------------------------------------


@dataclass
class BM25Pack:
    bm25: object                 # rank_bm25.BM25Okapi
    ids: list[str]               # ordered chunk ids, aligned with bm25 corpus
    id_to_idx: dict[str, int]    # reverse index for lookups
    id_to_meta: dict[str, dict]  # per-chunk metadata (source, law_id, article_num, lang, ...)


def load_bm25(pickle_path: Path) -> BM25Pack:
    with pickle_path.open("rb") as fh:
        payload = pickle.load(fh)
    return BM25Pack(
        bm25=payload["bm25"],
        ids=payload["ids"],
        id_to_idx={uid: i for i, uid in enumerate(payload["ids"])},
        id_to_meta=payload["id_to_meta"],
    )


# ----- Hybrid retriever --------------------------------------------------


RERANKER_MODEL = "BAAI/bge-reranker-v2-m3"


class HybridRetriever:
    """RRF fusion over Chroma vector search + BM25 lexical search.

    Article-number-matching chunks are prepended AFTER fusion so a large
    dense-vector signal from a semantically-adjacent article can't wash
    out an explicit lexical citation ("статья 54") in the query.

    Optional cross-encoder reranker (`BAAI/bge-reranker-v2-m3`) rescores
    the pooled candidates before final top-k selection. Article-boost
    hard-includes are still preserved at the front — they were explicitly
    asked for and shouldn't be pushed down by a semantic reranker.
    """

    def __init__(
        self,
        collection,
        bm25_pack: BM25Pack,
        embed_query: Callable[[str], list[float]],
        *,
        use_rerank: bool = True,
        reranker=None,
    ) -> None:
        self.collection = collection
        self.bm25_pack = bm25_pack
        self.embed_query = embed_query
        self.use_rerank = use_rerank
        self._reranker = reranker  # lazy-loaded on first call

    def _bm25_topk(self, query: str, k: int, lang: str | None) -> list[tuple[str, float]]:
        pack = self.bm25_pack
        tokens = expand_tokens(tokenize(query))
        if not tokens:
            return []
        scores = np.asarray(pack.bm25.get_scores(tokens), dtype=np.float32)
        if lang in ("ru", "kk"):
            mask = np.fromiter(
                (pack.id_to_meta[uid].get("lang") == lang for uid in pack.ids),
                dtype=bool,
                count=len(pack.ids),
            )
            scores = np.where(mask, scores, -np.inf)
        # partial sort for speed on a 50k-row corpus
        top_n = min(k, int((scores > -np.inf).sum()))
        if top_n <= 0:
            return []
        top_idx = np.argpartition(-scores, top_n - 1)[:top_n]
        top_idx = top_idx[np.argsort(-scores[top_idx])]
        return [(pack.ids[i], float(scores[i])) for i in top_idx if scores[i] > 0]

    def _vector_topk(self, query: str, k: int, lang: str | None) -> tuple[list[str], dict[str, dict], dict[str, float]]:
        q_vec = self.embed_query(query)
        where = {"lang": lang} if lang in ("ru", "kk") else None
        result = self.collection.query(
            query_embeddings=[q_vec],
            n_results=k,
            where=where,
            include=["documents", "metadatas", "distances"],
        )
        ids = list(result.get("ids", [[]])[0])
        docs = result.get("documents", [[]])[0] or []
        metas = result.get("metadatas", [[]])[0] or []
        dists = result.get("distances", [[]])[0] or []
        cache: dict[str, dict] = {}
        distance_map: dict[str, float] = {}
        for uid, d, m, dist in zip(ids, docs, metas, dists):
            cache[uid] = {"document": d, "metadata": m}
            distance_map[uid] = float(dist)
        return ids, cache, distance_map

    def _article_boost_ids(self, query: str, lang: str | None) -> list[str]:
        nums = extract_article_nums(query)
        if not nums:
            return []
        pack = self.bm25_pack
        wanted = set(nums)
        code_hint = detect_code_hint(query)
        matches: list[tuple[str, dict]] = []
        for uid, meta in pack.id_to_meta.items():
            if meta.get("source") != "laws":
                continue
            if lang in ("ru", "kk") and meta.get("lang") != lang:
                continue
            if str(meta.get("article_num", "")) not in wanted:
                continue
            if code_hint and meta.get("law_id") != code_hint:
                continue
            matches.append((uid, meta))
        # order: article-number position in the query, then chunk_index
        # (so chunk 0 wins over chunk 1), then lang for determinism.
        num_order = {n: i for i, n in enumerate(nums)}
        matches.sort(key=lambda p: (
            num_order.get(str(p[1].get("article_num", "")), 999),
            int(p[1].get("chunk_index", 0)),
            str(p[1].get("law_id", "")),
            str(p[1].get("lang", "")),
        ))
        return [uid for uid, _ in matches]

    def _get_reranker(self):
        if self._reranker is not None or not self.use_rerank:
            return self._reranker
        try:
            from sentence_transformers import CrossEncoder
        except ImportError:
            return None
        try:
            import torch
            device = "cpu"
            if torch.cuda.is_available():
                device = "cuda"
            elif getattr(torch.backends, "mps", None) is not None and torch.backends.mps.is_available():
                device = "mps"
            self._reranker = CrossEncoder(RERANKER_MODEL, device=device, max_length=512)
        except Exception:
            return None
        return self._reranker

    def retrieve(
        self,
        query: str,
        top_k: int = 5,
        lang: str | None = None,
        pool: int = 20,
        rrf_k: int = 60,
        boost_cap: int | None = 2,
    ) -> list[dict]:
        """Return top_k dicts. `boost_cap` limits how many article-boost hits
        can be prepended, to keep the result mixed."""
        # 1. Both retrievers on the same query
        vec_ids, doc_cache, vec_dist = self._vector_topk(query, pool, lang)
        bm25_hits = self._bm25_topk(query, pool, lang)
        bm25_ids = [uid for uid, _ in bm25_hits]
        bm25_score = {uid: s for uid, s in bm25_hits}

        # 2. RRF fusion
        rrf: dict[str, float] = {}
        for rank, uid in enumerate(vec_ids):
            rrf[uid] = rrf.get(uid, 0.0) + 1.0 / (rrf_k + rank + 1)
        for rank, uid in enumerate(bm25_ids):
            rrf[uid] = rrf.get(uid, 0.0) + 1.0 / (rrf_k + rank + 1)

        # 3. Article-number hard-include (bounded by boost_cap)
        boost_ids = self._article_boost_ids(query, lang)
        if boost_cap is not None:
            boost_ids = boost_ids[:boost_cap]

        # Union of ids we may need to display
        want_ids = set(boost_ids) | set(rrf.keys())
        missing = [uid for uid in want_ids if uid not in doc_cache]
        if missing:
            fetched = self.collection.get(ids=missing, include=["documents", "metadatas"])
            for uid, d, m in zip(fetched.get("ids", []),
                                  fetched.get("documents", []),
                                  fetched.get("metadatas", [])):
                doc_cache[uid] = {"document": d, "metadata": m}

        # Sort fused ids by fused score
        fused_sorted = [uid for uid, _ in sorted(rrf.items(), key=lambda kv: -kv[1])]

        # 4. Optional cross-encoder rerank of the fused candidates. The
        #    reranker reads (query, chunk_text) pairs and outputs a
        #    relevance score; we resort by that score. Article-boost
        #    hard-includes stay at the front — the user explicitly asked
        #    for that article, so a semantic reranker doesn't get to
        #    demote it.
        reranker = self._get_reranker()
        rerank_scores: dict[str, float] = {}
        if reranker is not None and fused_sorted:
            candidates = [uid for uid in fused_sorted if uid not in set(boost_ids)]
            if candidates:
                pairs = [(query, doc_cache.get(uid, {}).get("document", "")) for uid in candidates]
                # sentence-transformers CrossEncoder.predict returns a list of
                # relevance scores aligned with `pairs`. We normalise higher
                # is better.
                try:
                    scores = reranker.predict(pairs, batch_size=32, show_progress_bar=False)
                    for uid, s in zip(candidates, scores):
                        rerank_scores[uid] = float(s)
                    # Resort candidates by rerank score
                    candidates.sort(key=lambda u: -rerank_scores.get(u, 0.0))
                except Exception:
                    # If reranker inference fails, fall back to fused order.
                    pass
                fused_sorted = candidates

        # 5. Final ordering: boosted first, then fused/reranked (dedup)
        final_order: list[str] = []
        seen: set[str] = set()
        for uid in boost_ids + fused_sorted:
            if uid in seen:
                continue
            seen.add(uid)
            final_order.append(uid)
            if len(final_order) >= top_k:
                break

        results: list[dict] = []
        for uid in final_order:
            info = doc_cache.get(uid, {"document": "", "metadata": {}})
            results.append({
                "id": uid,
                "document": info.get("document", ""),
                "metadata": info.get("metadata", {}),
                "distance": vec_dist.get(uid),
                "bm25_score": bm25_score.get(uid),
                "fused_score": rrf.get(uid, 0.0),
                "rerank_score": rerank_scores.get(uid),
                "boosted": uid in set(boost_ids),
            })
        return results
