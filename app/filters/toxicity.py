"""Heuristic toxicity filter. Placeholder word list — real system plugs in a model here."""
from __future__ import annotations

from typing import Any

from app.filters.base import Filter

# Placeholder banned tokens. In production replace with a classifier
# (e.g., Perspective API, Detoxify, or a Cohere moderation model).
BANNED_WORDS: tuple[str, ...] = ("badword1", "badword2", "badword3")


class ToxicityFilter(Filter):
    name = "toxicity"

    def __init__(self, banned: tuple[str, ...] = BANNED_WORDS):
        self.banned = tuple(b.lower() for b in banned)

    def check(self, doc: dict[str, Any]) -> tuple[bool, str]:
        text = (doc.get("text") or "").lower()
        for bw in self.banned:
            if bw in text:
                return False, f"banned_word={bw}"
        return True, ""
