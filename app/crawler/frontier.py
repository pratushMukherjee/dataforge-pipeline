"""URL frontier with per-domain polite delay. In-memory, pure Python."""
from __future__ import annotations

import time
from collections import deque
from typing import Callable
from urllib.parse import urlparse


class URLFrontier:
    def __init__(
        self,
        *,
        per_domain_delay_sec: float = 1.0,
        time_fn: Callable[[], float] | None = None,
    ):
        self._queue: deque[str] = deque()
        self._seen: set[str] = set()
        self._last_fetched: dict[str, float] = {}
        self._delay = float(per_domain_delay_sec)
        self._time_fn = time_fn or time.monotonic

    def add(self, url: str) -> bool:
        url = url.strip()
        if not url or url in self._seen:
            return False
        self._seen.add(url)
        self._queue.append(url)
        return True

    def size(self) -> int:
        return len(self._queue)

    def next(self) -> str | None:
        """Pop next URL whose domain cooldown has elapsed; else None if all on cooldown."""
        if not self._queue:
            return None
        now = self._time_fn()
        n = len(self._queue)
        # rotate up to n times to find eligible URL
        for _ in range(n):
            url = self._queue.popleft()
            domain = urlparse(url).netloc
            last = self._last_fetched.get(domain, 0.0)
            if now - last >= self._delay:
                self._last_fetched[domain] = now
                return url
            # not yet eligible; keep at back
            self._queue.append(url)
        return None

    def peek_all(self) -> list[str]:
        return list(self._queue)
