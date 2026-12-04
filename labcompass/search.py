"""Search API used by the web app, the CLI, and the evaluation scripts.

    from labcompass import search
    search("I want to repair machine-checked proofs when software changes")
    # -> ['tringer', ...]   ranked faculty ids (BM25 by default)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import numpy as np

from .bm25 import BM25
from .corpus import DEFAULT_DATA, Passage, document_text, load_faculty, passages
from .fusion import reciprocal_rank_fusion
from .text import tokenize

METHODS = ("bm25", "semantic", "hybrid")
INTEREST_SIMILARITY_MINIMUM = 0.35


@dataclass
class InterestMatch:
    score: float = 0.0
    evidence_by_topic: dict[str, dict] = field(default_factory=dict)
    papers: dict[int, tuple[float, dict]] = field(default_factory=dict)


class LabCompass:
    def __init__(self, data_path: str | Path = DEFAULT_DATA, semantic: bool = True, model_name: str | None = None):
        self.faculty = load_faculty(data_path)
        self.by_id = {f["id"]: f for f in self.faculty}
        self.ids = [f["id"] for f in self.faculty]
        self.bm25 = BM25([tokenize(document_text(f)) for f in self.faculty])
        self.passages: list[Passage] = [p for f in self.faculty for p in passages(f)]
        self.passage_owner = np.array([self.ids.index(p.faculty_id) for p in self.passages])
        passage_docs = [tokenize(p.searchable_text) for p in self.passages]
        self.passage_tokens = [set(doc) for doc in passage_docs]
        self.passage_bm25 = BM25(passage_docs)
        self.paper_indices = [i for i, p in enumerate(self.passages) if p.kind == "paper"]
        self.paper_bm25 = BM25([passage_docs[i] for i in self.paper_indices])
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
            results.append(self._result(fid, rank, score, self.evidence(query, fid, method, sims)))
        return results

    def _result(self, fid: str, rank: int, score: float, evidence: dict) -> dict:
        f = self.by_id[fid]
        return {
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
            "evidence": evidence,
        }

    def _rank_passages(self, query, method, indices, index):
        terms = tokenize(query)
        lexical = index.scores(terms) if method != "semantic" else None
        dense = self.semantic.passage_scores(query)[indices] if method != "bm25" else None
        rankings = []
        for scores, minimum in ((lexical, 0), (dense, INTEREST_SIMILARITY_MINIMUM)):
            if scores is not None:
                rankings.append([int(i) for i in np.argsort(-scores, kind="stable") if scores[i] > minimum])
        ranked = reciprocal_rank_fusion(rankings)
        return [(indices[i], score, set(terms) & self.passage_tokens[indices[i]]) for i, score in ranked]

    def search_interests(
        self, interests: list[tuple[str, bool]], k: int = 5, method: str = "bm25",
        areas: list[str] | None = None, papers_only: bool = False,
    ) -> list[dict]:
        """Rank passages per interest and group the supporting evidence by faculty."""
        indices = self.paper_indices if papers_only else range(len(self.passages))
        index = self.paper_bm25 if papers_only else self.passage_bm25
        wanted = set(areas or [])
        matches: dict[str, InterestMatch] = {}
        for topic, _ in interests:
            for i, score, terms in self._rank_passages(topic, method, indices, index):
                passage = self.passages[i]
                fid = passage.faculty_id
                if wanted and self.by_id[fid].get("area") not in wanted:
                    continue
                match = matches.setdefault(fid, InterestMatch())
                evidence = {
                    "kind": passage.kind, "label": passage.label, "text": passage.text,
                    "url": passage.url, "year": passage.year, "abstract": passage.abstract,
                    "abstract_source": passage.abstract_source, "matched_terms": sorted(terms),
                }
                if topic not in match.evidence_by_topic:
                    match.score += score
                    match.evidence_by_topic[topic] = evidence
                if passage.kind == "paper":
                    previous = match.papers.get(i)
                    if previous is None or score > previous[0]:
                        match.papers[i] = (score, evidence)
        required_topics = {topic for topic, required in interests if required}
        ranked = [
            (fid, match) for fid, match in matches.items()
            if required_topics <= match.evidence_by_topic.keys()
        ]
        ranked.sort(key=lambda item: (-len(item[1].evidence_by_topic), -item[1].score, item[0]))
        results = []
        for rank, (fid, match) in enumerate(ranked[:k], start=1):
            papers = sorted(match.papers.values(), key=lambda item: -item[0])
            evidence = {
                "best": next(iter(match.evidence_by_topic.values())),
                "paper": papers[0][1] if papers else None,
                "papers": [paper for _, paper in papers[:3]],
                "interests": [
                    {"topic": topic, "required": required, "best": match.evidence_by_topic.get(topic)}
                    for topic, required in interests
                ],
            }
            results.append(self._result(fid, rank, match.score, evidence))
        return results


@lru_cache(maxsize=1)
def _default(semantic: bool = True) -> LabCompass:
    return LabCompass(semantic=semantic)


def search(query: str, k: int = 5, method: str = "bm25", areas=None) -> list[str]:
    """Rank faculty for applicant text. Returns faculty ids, best first.

    Pass `areas` (a list of research-area names) to only return people in those areas.
    """
    return _default(method != "bm25").search(query, k=k, method=method, areas=areas)
