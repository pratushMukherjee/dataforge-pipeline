"""Fetcher tests using httpx.MockTransport."""
from __future__ import annotations

import httpx
import pytest

from app.crawler.fetcher import Fetcher
from app.crawler.robots import RobotsCache


def _make_fetcher(transport: httpx.MockTransport) -> Fetcher:
    client = httpx.Client(transport=transport, base_url="http://example.test")
    robots = RobotsCache(user_agent="DataForgeBot/0.1")
    return Fetcher(client=client, robots=robots, user_agent="DataForgeBot/0.1", backoffs=(0.0, 0.0, 0.0))


def test_200_ok_returns_content(httpx_mock_transport):
    fetcher = _make_fetcher(httpx_mock_transport)
    result = fetcher.fetch("http://example.test/clean")
    assert result["status"] == 200
    assert "Information retrieval" in result["content"]
    assert result["error"] is None


def test_404_returns_status_with_empty_content(httpx_mock_transport):
    fetcher = _make_fetcher(httpx_mock_transport)
    result = fetcher.fetch("http://example.test/missing")
    assert result["status"] == 404
    assert result["content"] == ""
    assert result["error"] == "http_404"


def test_robots_disallow_skips_request(make_mock_transport):
    # Build a transport whose robots.txt disallows /private/
    calls: list[str] = []

    def robots_handler(request: httpx.Request) -> httpx.Response:
        calls.append("robots")
        body = b"User-agent: *\nDisallow: /private/\n"
        return httpx.Response(200, content=body, headers={"content-type": "text/plain"})

    def private_handler(request: httpx.Request) -> httpx.Response:
        calls.append("private")
        return httpx.Response(200, text="should not be reached")

    transport = make_mock_transport(
        {"/robots.txt": robots_handler, "/private/secret": private_handler}
    )
    fetcher = _make_fetcher(transport)
    result = fetcher.fetch("http://example.test/private/secret")
    assert result["error"] == "skipped_by_robots"
    assert result["content"] == ""
    # private endpoint must never have been called.
    assert "private" not in calls


def test_retries_5xx_then_succeeds(make_mock_transport):
    state = {"count": 0}

    def flaky_handler(request: httpx.Request) -> httpx.Response:
        state["count"] += 1
        if state["count"] == 1:
            return httpx.Response(500, text="boom")
        return httpx.Response(200, text="<html><body><p>ok</p></body></html>")

    def robots_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, text="")

    transport = make_mock_transport(
        {"/flaky": flaky_handler, "/robots.txt": robots_handler}
    )
    fetcher = _make_fetcher(transport)
    result = fetcher.fetch("http://example.test/flaky")
    assert result["status"] == 200
    assert "<p>ok</p>" in result["content"]
    assert state["count"] >= 2
