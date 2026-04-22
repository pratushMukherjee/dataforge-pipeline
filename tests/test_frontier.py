"""Frontier tests with injected fake clock."""
from __future__ import annotations

from app.crawler.frontier import URLFrontier


def test_add_dedupes_urls():
    f = URLFrontier(per_domain_delay_sec=0.0)
    assert f.add("http://a.test/1") is True
    assert f.add("http://a.test/1") is False
    assert f.size() == 1


def test_next_returns_insertion_order_when_no_cooldown():
    f = URLFrontier(per_domain_delay_sec=0.0)
    f.add("http://a.test/1")
    f.add("http://b.test/1")
    f.add("http://c.test/1")
    assert f.next() == "http://a.test/1"
    assert f.next() == "http://b.test/1"
    assert f.next() == "http://c.test/1"
    assert f.next() is None


def test_per_domain_cooldown_skips_to_another_domain():
    clock = {"t": 1000.0}

    def now() -> float:
        return clock["t"]

    f = URLFrontier(per_domain_delay_sec=1.0, time_fn=now)
    f.add("http://a.test/1")
    f.add("http://a.test/2")
    f.add("http://b.test/1")

    # First call takes a.test/1, then a.test/2 is still cooling so b.test/1 comes next.
    assert f.next() == "http://a.test/1"
    assert f.next() == "http://b.test/1"

    # a.test is still on cooldown -> cannot serve a.test/2 yet.
    assert f.next() is None

    clock["t"] += 2.0  # jump past delay
    assert f.next() == "http://a.test/2"


def test_empty_frontier_returns_none():
    f = URLFrontier()
    assert f.next() is None
    assert f.size() == 0
