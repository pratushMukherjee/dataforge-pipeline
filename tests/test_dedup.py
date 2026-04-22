"""Dedup filter tests (MinHash + semantic)."""
from __future__ import annotations

from app.crawler.extractor import extract
from app.filters.minhash_dedup import MinHashDedupFilter
from app.filters.semantic_dedup import SemanticDedupFilter


def _doc(fixture_html, name, url):
    out = extract(fixture_html(name), url)
    return {"url": url, "title": out["title"], "text": out["text"]}


def test_minhash_first_passes_nearDup_fails_unrelated_passes(fixture_html):
    flt = MinHashDedupFilter(threshold=0.8)

    a = _doc(fixture_html, "page_dup_a.html", "http://example.test/dup_a")
    b = _doc(fixture_html, "page_dup_b.html", "http://example.test/dup_b")
    clean = _doc(fixture_html, "page_clean.html", "http://example.test/clean")

    passed, _ = flt.check(a)
    assert passed, "first doc should pass"

    passed_b, reason_b = flt.check(b)
    assert not passed_b, f"near-dup B should be rejected, got {reason_b!r}"
    assert reason_b.startswith("near_dup_jaccard=")

    passed_c, reason_c = flt.check(clean)
    assert passed_c, f"unrelated doc should pass, got {reason_c!r}"


def test_semantic_paraphrase_triggers_threshold(fixture_html):
    flt = SemanticDedupFilter(threshold=0.85)
    a = _doc(fixture_html, "page_dup_a.html", "http://example.test/dup_a")
    p = _doc(fixture_html, "page_paraphrase.html", "http://example.test/paraphrase")

    passed_a, _ = flt.check(a)
    assert passed_a

    passed_p, reason_p = flt.check(p)
    assert not passed_p, f"paraphrase should fail semantic dedup, got {reason_p!r}"
    assert reason_p.startswith("semantic_sim=")


def test_minhash_paraphrase_may_pass(fixture_html):
    """Paraphrase should pass MinHash (the whole point) so semantic catches it later."""
    flt = MinHashDedupFilter(threshold=0.8)
    a = _doc(fixture_html, "page_dup_a.html", "http://example.test/dup_a")
    p = _doc(fixture_html, "page_paraphrase.html", "http://example.test/paraphrase")
    assert flt.check(a)[0] is True
    passed, _ = flt.check(p)
    assert passed, "paraphrase should pass MinHash so semantic dedup can catch it"


def test_semantic_unrelated_passes(fixture_html):
    flt = SemanticDedupFilter(threshold=0.85)
    a = _doc(fixture_html, "page_dup_a.html", "http://example.test/dup_a")
    clean = _doc(fixture_html, "page_clean.html", "http://example.test/clean")
    assert flt.check(a)[0] is True
    assert flt.check(clean)[0] is True
