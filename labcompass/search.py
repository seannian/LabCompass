"""Search API used by the web app, the CLI, and the evaluation scripts.

    from labcompass import search
    search("I want to repair machine-checked proofs when software changes")
    # -> ['tringer', ...]   ranked faculty ids (BM25 by default)
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np

from .bm25 import BM25
from .corpus import DEFAULT_DATA, Passage, document_text, load_faculty, passages
from .fusion import reciprocal_rank_fusion
from .text import tokenize

METHODS = ("bm25", "semantic", "hybrid")


class LabCompass:
    def __init__(self, data_path: str | Path = DEFAULT_DATA, semantic: bool = True, model_name: str | None = None):
        self.faculty = load_faculty(data_path)
        self.by_id = {f["id"]: f for f in self.faculty}
        self.ids = [f["id"] for f in self.faculty]
        self.bm25 = BM25([tokenize(document_text(f)) for f in self.faculty])
        self.passages: list[Passage] = [p for f in self.faculty for p in passages(f)]
        self.passage_owner = np.array([self.ids.index(p.faculty_id) for p in self.passages])
        self.passage_tokens = [set(tokenize(p.text)) for p in self.passages]
        self._semantic = None
        self._semantic_enabled = semantic
        self._model_name = model_name

    # ------------------------------------------------------------------ ranking
    @property
    def semantic(self):
        if self._semantic is None:
            if not self._semantic_enabled:
                raise RuntimeError("semantic search is disabled for this instance")
            from .semantic import DEFAULT_MODEL, SemanticIndex

            self._semantic = SemanticIndex(self.passages, self._model_name or DEFAULT_MODEL)
        return self._semantic

    def rank_bm25(self, query: str) -> list[tuple[str, float]]:
        scores = self.bm25.scores(tokenize(query))
        order = np.argsort(-scores, kind="stable")
        return [(self.ids[i], float(scores[i])) for i in order if scores[i] > 0]

    def rank_semantic(self, query: str) -> list[tuple[str, float]]:
        sims = self.semantic.passage_scores(query)
        best = np.full(len(self.ids), -1.0)
        np.maximum.at(best, self.passage_owner, sims)
        order = np.argsort(-best, kind="stable")
        return [(self.ids[i], float(best[i])) for i in order]

    def rank(self, query: str, method: str = "bm25") -> list[tuple[str, float]]:
        if method not in METHODS:
            raise ValueError(f"method must be one of {METHODS}")
        if method == "bm25":
            return self.rank_bm25(query)
        if method == "semantic":
            return self.rank_semantic(query)
        lexical = [fid for fid, _ in self.rank_bm25(query)]
        dense = [fid for fid, _ in self.rank_semantic(query)]
        return reciprocal_rank_fusion([lexical, dense])

    def rank_filtered(self, query: str, method: str = "bm25", areas=None) -> list[tuple[str, float]]:
        """Rank everyone, then keep only people in `areas` (all areas when empty)."""
        ranked = self.rank(query, method)
        if areas:
            wanted = set(areas)
            ranked = [(fid, s) for fid, s in ranked if self.by_id[fid].get("area") in wanted]
        return ranked

    def search(self, query: str, k: int = 5, method: str = "bm25", areas=None) -> list[str]:
        """Return the ids of the top-k faculty for this applicant text, optionally within some areas."""
        return [fid for fid, _ in self.rank_filtered(query, method, areas)[:k]]

    # ----------------------------------------------------------------- evidence
    def evidence(self, query: str, fid: str, method: str = "bm25", sims: np.ndarray | None = None) -> dict:
        """Pick the passages that best explain why `fid` matched `query`."""
        q_terms = set(tokenize(query))
        idx = np.where(self.passage_owner == self.ids.index(fid))[0]
        scored = []
        for i in idx:
            matched = q_terms & self.passage_tokens[i]
            lexical = sum(self.bm25.idf.get(t, 0.0) for t in matched)
            dense = float(sims[i]) if sims is not None else 0.0
            scored.append((lexical / 10.0 + dense if method != "bm25" else lexical + 0.01 * dense, i, matched))
        scored.sort(key=lambda s: -s[0])

        def pack(entry):
            score, i, matched = entry
            p = self.passages[i]
            return {"kind": p.kind, "label": p.label, "text": p.text, "url": p.url, "year": p.year,
                    "matched_terms": sorted(matched), "score": round(float(score), 4)}

        best = pack(scored[0]) if scored else None
        papers = [s for s in scored if self.passages[s[1]].kind == "paper"]
        paper = pack(papers[0]) if papers else None
        return {"best": best, "paper": paper}

    def search_with_evidence(self, query: str, k: int = 5, method: str = "bm25", areas=None) -> list[dict]:
        ranked = self.rank_filtered(query, method, areas)[:k]
        sims = None
        if method != "bm25" or (self._semantic is not None):
            sims = self.semantic.passage_scores(query)
        results = []
        for rank, (fid, score) in enumerate(ranked, start=1):
            f = self.by_id[fid]
            results.append({
                "rank": rank,
                "id": fid,
                "score": round(score, 4),
                "name": f["name"],
                "title": f.get("title"),
                "area": f.get("area"),
                "profile_url": f["profile_url"],
                "lab": f.get("lab"),
                "links": f.get("links", []),
                "contact": f.get("contact"),
                "evidence": self.evidence(query, fid, method, sims),
            })
        return results


@lru_cache(maxsize=1)
def _default(semantic: bool = True) -> LabCompass:
    return LabCompass(semantic=semantic)


def search(query: str, k: int = 5, method: str = "bm25", areas=None) -> list[str]:
    """Rank faculty for applicant text. Returns faculty ids, best first.

    Pass `areas` (a list of research-area names) to only return people in those areas.
    """
    return _default(method != "bm25").search(query, k=k, method=method, areas=areas)
