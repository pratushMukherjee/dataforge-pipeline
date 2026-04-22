"""Base Filter protocol. Each filter returns (passed, reason)."""
from __future__ import annotations

from typing import Any


class Filter:
    name: str = "filter"

    def check(self, doc: dict[str, Any]) -> tuple[bool, str]:
        """Return (passed, reason). Empty string reason when passed."""
        raise NotImplementedError
