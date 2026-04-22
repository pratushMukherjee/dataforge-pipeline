"""Integration tests for the full pipeline."""
from __future__ import annotations

from pathlib import Path

from app.crawler.extractor import extract
from app.pipeline import Pipeline, default_filters
from app.storage.models import Document, DocStatus, FilterResult

FIXTURES = Path(__file__).resolve().parent / "fixtures"

# Deterministic processing order. Shows the full cross-section of filter outcomes.
ORDER = [
    "page_clean.html",        # passes everything -> accepted
    "page_boilerplate.html",  # fails length
    "page_french.html",       # fails language
    "page_short.html",        # fails length
    "page_toxic.html",        # fails toxicity
    "page_dup_a.html",        # first dedup doc -> accepted
    "page_dup_b.html",        # near dup of A -> MinHash reject
    "page_paraphrase.html",   # passes MinHash, rejected by semantic dedup
    "index.html",             # short nav page -> fails length
]

EXPECTED_ACCEPTED = {"page_clean.html", "page_dup_a.html"}


def _process_all(pipeline: Pipeline) -> list[dict]:
    results = []
    for fname in ORDER:
        html = (FIXTURES / fname).read_text(encoding="utf-8")
        url = f"http://example.test/{Path(fname).stem}"
        extracted = extract(html, url)
        doc = {
            "url": url,
            "title": extracted["title"],
            "text": extracted["text"],
            "lang_hint": extracted.get("lang_hint"),
        }
        out = pipeline.process(doc)
        out["_fname"] = fname
        results.append(out)
    return results


def test_end_to_end_accepted_count(pipeline, repo):
    results = _process_all(pipeline)
    accepted = {r["_fname"] for r in results if r["accepted"]}
    assert accepted == EXPECTED_ACCEPTED, f"accepted={accepted}"
    assert repo.count_documents() == len(EXPECTED_ACCEPTED)


def test_filter_results_recorded(pipeline, repo):
    _process_all(pipeline)
    total_records = repo.session.query(FilterResult).count()
    # Every fixture should produce at least one FilterResult row.
    assert total_records >= len(ORDER)
    # Each accepted fixture runs through all 5 filters.
    accepted_urls = [
        f"http://example.test/{Path(n).stem}" for n in EXPECTED_ACCEPTED
    ]
    for url in accepted_urls:
        per_url = (
            repo.session.query(FilterResult).filter(FilterResult.url == url).all()
        )
        assert len(per_url) == 5, f"{url} produced {len(per_url)} filter results"
        assert all(fr.passed for fr in per_url)


def test_rejected_not_persisted_as_documents(pipeline, repo):
    _process_all(pipeline)
    persisted_urls = {d.url for d in repo.session.query(Document).all()}
    expected_urls = {
        f"http://example.test/{Path(n).stem}" for n in EXPECTED_ACCEPTED
    }
    assert persisted_urls == expected_urls
    for d in repo.session.query(Document).all():
        assert d.status == DocStatus.accepted
