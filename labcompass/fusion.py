"""Reciprocal rank fusion (Cormack, Clarke & Buettcher, SIGIR 2009)."""

from __future__ import annotations

from collections import defaultdict


def reciprocal_rank_fusion(rankings: list[list[str]], k: int = 60) -> list[tuple[str, float]]:
    """Fuse ranked lists of ids. Each id scores sum(1 / (k + rank)) over the lists it appears in.

    Ties (common when two people swap places across the lists) are broken by
    the first list's order, so the hybrid ranking defers to BM25 on a tie.
    """
    scores: dict[str, float] = defaultdict(float)
    first_rank: dict[str, int] = {}
    for li, ranking in enumerate(rankings):
        for rank, item in enumerate(ranking, start=1):
            scores[item] += 1.0 / (k + rank)
            if li == 0:
                first_rank[item] = rank
    worst = max((len(r) for r in rankings), default=0) + 1
    return sorted(scores.items(), key=lambda kv: (-kv[1], first_rank.get(kv[0], worst), kv[0]))
