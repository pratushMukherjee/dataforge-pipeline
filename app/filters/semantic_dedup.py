"""Semantic dedup via TF-IDF + cosine. Sklearn-only (no torch)."""
from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.filters.base import Filter


class SemanticDedupFilter(Filter):
    name = "semantic_dedup"

    def __init__(self, threshold: float = 0.92, max_features: int = 4096):
        self.threshold = float(threshold)
        self.max_features = int(max_features)
        self._corpus: list[str] = []

    def _fit_and_score(self, new_text: str) -> float:
        texts = [*self._corpus, new_text]
        vec = TfidfVectorizer(
            ngram_range=(1, 2),
            max_features=self.max_features,
            lowercase=True,
        )
        matrix = vec.fit_transform(texts)
        new_vec = matrix[-1]
        if matrix.shape[0] <= 1:
            return 0.0
        existing = matrix[:-1]
        sims = cosine_similarity(new_vec, existing)
        return float(np.max(sims)) if sims.size else 0.0

    def check(self, doc: dict[str, Any]) -> tuple[bool, str]:
        text = (doc.get("text") or "").strip()
        if not text:
            return False, "empty_text"
        if not self._corpus:
            self._corpus.append(text)
            return True, ""
        max_sim = self._fit_and_score(text)
        if max_sim >= self.threshold:
            return False, f"semantic_sim={max_sim:.3f}"
        self._corpus.append(text)
        return True, ""

    def reset(self) -> None:
        self._corpus.clear()
