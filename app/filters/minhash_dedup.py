"""MinHash LSH near-duplicate filter."""
from __future__ import annotations

import re
from typing import Any

from datasketch import MinHash, MinHashLSH

from app.filters.base import Filter

_TOK_RE = re.compile(r"\w+", re.UNICODE)


def _tokens(text: str) -> list[str]:
    return [t.lower() for t in _TOK_RE.findall(text or "")]


def _shingles(tokens: list[str], k: int = 5) -> list[str]:
    if len(tokens) < k:
        return [" ".join(tokens)] if tokens else []
    return [" ".join(tokens[i : i + k]) for i in range(len(tokens) - k + 1)]


def compute_minhash(text: str, num_perm: int = 128) -> MinHash:
    m = MinHash(num_perm=num_perm)
    for sh in _shingles(_tokens(text)):
        m.update(sh.encode("utf-8"))
    return m


class MinHashDedupFilter(Filter):
    name = "minhash_dedup"

    def __init__(self, threshold: float = 0.8, num_perm: int = 128):
        self.threshold = float(threshold)
        self.num_perm = int(num_perm)
        self.lsh = MinHashLSH(threshold=self.threshold, num_perm=self.num_perm)
        self._minhashes: dict[str, MinHash] = {}
        self._counter = 0

    def check(self, doc: dict[str, Any]) -> tuple[bool, str]:
        text = doc.get("text") or ""
        mh = compute_minhash(text, num_perm=self.num_perm)

        neighbors = self.lsh.query(mh)
        if neighbors:
            # Use exact Jaccard on the first neighbor as diagnostic.
            for key in neighbors:
                other = self._minhashes.get(key)
                if other is None:
                    continue
                j = mh.jaccard(other)
                if j >= self.threshold:
                    return False, f"near_dup_jaccard={j:.2f}"

        key = doc.get("url") or f"doc_{self._counter}"
        self._counter += 1
        # avoid duplicate keys in LSH
        if key in self._minhashes:
            key = f"{key}#{self._counter}"
        self.lsh.insert(key, mh)
        self._minhashes[key] = mh
        # stash signature for persistence
        doc["_minhash"] = mh
        return True, ""
