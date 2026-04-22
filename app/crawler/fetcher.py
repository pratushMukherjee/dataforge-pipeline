"""HTTP fetcher with robots check and retry-on-5xx."""
from __future__ import annotations

import logging
import time
from typing import Any

import httpx

from app.crawler.robots import RobotsCache

log = logging.getLogger(__name__)


class Fetcher:
    def __init__(
        self,
        client: httpx.Client,
        robots: RobotsCache,
        user_agent: str = "DataForgeBot/0.1",
        *,
        max_retries: int = 3,
        timeout: float = 5.0,
        backoffs: tuple[float, ...] = (0.1, 0.2, 0.4),
    ):
        self.client = client
        self.robots = robots
        self.user_agent = user_agent
        self.max_retries = max_retries
        self.timeout = timeout
        self.backoffs = backoffs

    def fetch(self, url: str) -> dict[str, Any]:
        if not self.robots.allowed(url, self.client):
            return {
                "status": None,
                "url": url,
                "final_url": url,
                "content": "",
                "content_type": None,
                "error": "skipped_by_robots",
            }

        last_error: str | None = None
        for attempt in range(self.max_retries):
            try:
                resp = self.client.get(
                    url,
                    headers={"User-Agent": self.user_agent},
                    timeout=self.timeout,
                    follow_redirects=True,
                )
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                log.warning("fetch transport error %s (attempt %s)", last_error, attempt + 1)
                if attempt < self.max_retries - 1:
                    time.sleep(self.backoffs[min(attempt, len(self.backoffs) - 1)])
                    continue
                return {
                    "status": None,
                    "url": url,
                    "final_url": url,
                    "content": "",
                    "content_type": None,
                    "error": last_error,
                }

            if 500 <= resp.status_code < 600:
                last_error = f"http_{resp.status_code}"
                log.warning("fetch 5xx %s (attempt %s)", last_error, attempt + 1)
                if attempt < self.max_retries - 1:
                    time.sleep(self.backoffs[min(attempt, len(self.backoffs) - 1)])
                    continue
                return {
                    "status": resp.status_code,
                    "url": url,
                    "final_url": str(resp.url),
                    "content": "",
                    "content_type": resp.headers.get("content-type"),
                    "error": last_error,
                }

            content = resp.text if resp.status_code == 200 else ""
            return {
                "status": resp.status_code,
                "url": url,
                "final_url": str(resp.url),
                "content": content,
                "content_type": resp.headers.get("content-type"),
                "error": None if resp.status_code == 200 else f"http_{resp.status_code}",
            }

        return {
            "status": None,
            "url": url,
            "final_url": url,
            "content": "",
            "content_type": None,
            "error": last_error or "unknown_error",
        }
