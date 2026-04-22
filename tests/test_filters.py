"""Filter unit tests: language / length / toxicity."""
from __future__ import annotations

from app.crawler.extractor import extract
from app.filters.language import LanguageFilter
from app.filters.length import LengthFilter
from app.filters.toxicity import ToxicityFilter


def _doc_from_fixture(fixture_html, name, url="http://example.test/x"):
    html = fixture_html(name)
    out = extract(html, url)
    return {"url": url, "title": out["title"], "text": out["text"]}


def test_language_filter_english_passes(fixture_html):
    doc = _doc_from_fixture(fixture_html, "page_clean.html")
    flt = LanguageFilter(accepted=["en"])
    passed, reason = flt.check(doc)
    assert passed, reason
    assert doc.get("lang") == "en"


def test_language_filter_french_fails(fixture_html):
    doc = _doc_from_fixture(fixture_html, "page_french.html")
    flt = LanguageFilter(accepted=["en"])
    passed, reason = flt.check(doc)
    assert not passed
    assert reason.startswith("lang=")
    assert "en" not in reason  # detected is not en


def test_length_filter_short_fails(fixture_html):
    doc = _doc_from_fixture(fixture_html, "page_short.html")
    flt = LengthFilter(min_tokens=50, max_tokens=5000)
    passed, reason = flt.check(doc)
    assert not passed
    assert reason.startswith("tokens=")


def test_length_filter_clean_passes(fixture_html):
    doc = _doc_from_fixture(fixture_html, "page_clean.html")
    flt = LengthFilter(min_tokens=50, max_tokens=5000)
    passed, reason = flt.check(doc)
    assert passed, reason
    assert doc.get("n_tokens", 0) >= 50


def test_toxicity_filter_toxic_fails(fixture_html):
    doc = _doc_from_fixture(fixture_html, "page_toxic.html")
    flt = ToxicityFilter()
    passed, reason = flt.check(doc)
    assert not passed
    assert reason.startswith("banned_word=")


def test_toxicity_filter_clean_passes(fixture_html):
    doc = _doc_from_fixture(fixture_html, "page_clean.html")
    flt = ToxicityFilter()
    passed, reason = flt.check(doc)
    assert passed, reason
