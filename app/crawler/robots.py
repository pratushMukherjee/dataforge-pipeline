"""robots.txt caching. Graceful fallback to allowed=True on fetch failure."""
from __future__ import annotations

import logging
from typing import Any
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

log = logging.getLogger(__name__)


class RobotsCache:
    def __init__(self, user_agent: str = "DataForgeBot/0.1"):
        self.user_agent = user_agent
        self._cache: dict[str, RobotFileParser | None] = {}

    def _robots_url(self, url: str) -> tuple[str, str]:
        parts = urlparse(url)
        base = f"{parts.scheme}://{parts.netloc}"
        return base, f"{base}/robots.txt"

    def _load(self, url: str, client: httpx.Client) -> RobotFileParser | None:
        base, robots_url = self._robots_url(url)
        if base in self._cache:
            return self._cache[base]
        parser = RobotFileParser()
        try:
            resp = client.get(robots_url, timeout=5.0)
            if resp.status_code >= 400:
                log.info("robots.txt %s -> %s; defaulting to allow", robots_url, resp.status_code)
                self._cache[base] = None
                return None
            parser.parse(resp.text.splitlines())
        except Exception as exc:  # noqa: BLE001
            log.info("robots.txt fetch failed for %s (%s); defaulting to allow", robots_url, exc)
            self._cache[base] = None
            return None
        self._cache[base] = parser
        return parser

    def allowed(self, url: str, client: httpx.Client) -> bool:
        parser = self._load(url, client)
        if parser is None:
            return True
        try:
            return bool(parser.can_fetch(self.user_agent, url))
        except Exception:  # noqa: BLE001
            return True

    def clear(self) -> None:
        self._cache.clear()
