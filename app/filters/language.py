"""Language filter using langdetect. Deterministic seed."""
from __future__ import annotations

from typing import Any

from langdetect import DetectorFactory, LangDetectException, detect

from app.filters.base import Filter

DetectorFactory.seed = 0


class LanguageFilter(Filter):
    name = "language"

    def __init__(self, accepted: list[str]):
        self.accepted = {a.lower() for a in accepted}

    def check(self, doc: dict[str, Any]) -> tuple[bool, str]:
        text = (doc.get("text") or "").strip()
        if not text:
            return False, "lang=empty"
        try:
            lang = detect(text)
        except LangDetectException:
            return False, "lang=undetected"
        doc["lang"] = lang
        if lang in self.accepted:
            return True, ""
        return False, f"lang={lang}"
