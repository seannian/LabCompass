"""Dense retrieval with a Sentence-Transformers model.

Each faculty member is represented by the embeddings of their evidence passages
(interests, paper titles, lab and research descriptions). A person's semantic
score is their best-matching passage's cosine similarity to the query, so the
passage that produced the score is also the evidence we can show.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import numpy as np

os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

from .corpus import Passage

DEFAULT_MODEL = os.environ.get("LABCOMPASS_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
CACHE_DIR = Path(__file__).resolve().parent.parent / "data"


class SemanticIndex:
    def __init__(self, passages: list[Passage], model_name: str = DEFAULT_MODEL, cache: bool = True):
        from sentence_transformers import SentenceTransformer  # imported lazily: heavy

        self.model_name = model_name
        self.model = SentenceTransformer(model_name)
        self.passages = passages
        texts = [p.searchable_text for p in passages]
        key = hashlib.sha1(("\n".join(texts) + model_name).encode()).hexdigest()[:16]
        path = CACHE_DIR / f"embeddings_{key}.npy"
        if cache and path.exists():
            self.matrix = np.load(path)
        else:
            self.matrix = self.encode(texts)
            if cache:
                np.save(path, self.matrix)

    def encode(self, texts: list[str]) -> np.ndarray:
        return np.asarray(self.model.encode(texts, normalize_embeddings=True, batch_size=64,
                                            show_progress_bar=False), dtype=np.float32)

    def passage_scores(self, query: str) -> np.ndarray:
        words = query.split()
        if len(words) <= 120:
            return self.matrix @ self.encode([query])[0]

        # Overlap windows so projects near the end of a résumé can still match.
        chunks = [" ".join(words[start:start + 120]) for start in range(0, len(words) - 20, 100)]
        return (self.matrix @ self.encode(chunks).T).max(axis=1)
