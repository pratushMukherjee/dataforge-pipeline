"""Extractor tests."""
from __future__ import annotations

import re

from app.crawler.extractor import extract


def _word_count(text: str) -> int:
    return len(re.findall(r"\w+", text))


def test_clean_page_extracts_text_and_title(fixture_html):
    html = fixture_html("page_clean.html")
    out = extract(html, "http://example.test/clean")
    assert out["title"] == "The History of Information Retrieval"
    assert _word_count(out["text"]) >= 200


def test_boilerplate_short_after_extraction(fixture_html):
    html = fixture_html("page_boilerplate.html")
    out = extract(html, "http://example.test/boilerplate")
    wc = _word_count(out["text"])
    assert wc < 50, f"expected boilerplate text < 50 words, got {wc}: {out['text']!r}"


def test_script_content_never_appears(fixture_html):
    html = fixture_html("page_clean.html")
    out = extract(html, "http://example.test/clean")
    assert "should not appear" not in out["text"]
    assert "tracker" not in out["text"]
