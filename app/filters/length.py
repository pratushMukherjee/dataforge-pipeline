"""Token-count length filter."""
from __future__ import annotations

import re
from typing import Any

from app.filters.base import Filter

_TOK_RE = re.compile(r"\w+", re.UNICODE)


def count_tokens(text: str) -> int:
    return len(_TOK_RE.findall(text or ""))


class LengthFilter(Filter):
    name = "length"

    def __init__(self, min_tokens: int, max_tokens: int):
        self.min_tokens = int(min_tokens)
        self.max_tokens = int(max_tokens)

    def check(self, doc: dict[str, Any]) -> tuple[bool, str]:
        n = count_tokens(doc.get("text") or "")
        doc["n_tokens"] = n
        if n < self.min_tokens:
            return False, f"tokens={n}"
        if n > self.max_tokens:
            return False, f"tokens={n}"
        return True, ""
