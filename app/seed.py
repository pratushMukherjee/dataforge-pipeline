"""Seed DB with local fixtures so dashboard has non-zero values on fresh install."""
from __future__ import annotations

import logging
from pathlib import Path

from app.crawler.extractor import extract
from app.pipeline import Pipeline, default_filters
from app.storage.db import SessionLocal
from app.storage.repo import Repo

log = logging.getLogger(__name__)


def _fixtures_dir() -> Path:
    # tests/fixtures is reused as the seed corpus.
    return Path(__file__).resolve().parent.parent / "tests" / "fixtures"


def seed_if_empty() -> int:
    """Returns the number of fixtures processed (not necessarily accepted)."""
    session = SessionLocal()
    repo = Repo(session)
    try:
        if repo.count_documents() > 0:
            return 0
        fx = _fixtures_dir()
        html_files = sorted(p for p in fx.glob("*.html"))
        if not html_files:
            log.info("seed: no fixtures found at %s", fx)
            return 0

        pipeline = Pipeline(filters=default_filters(), repo=repo)
        processed = 0
        for html_path in html_files:
            try:
                html = html_path.read_text(encoding="utf-8", errors="ignore")
            except OSError as exc:
                log.warning("seed: cannot read %s (%s)", html_path, exc)
                continue
            url = f"http://seed.local/{html_path.stem}"
            extracted = extract(html, url)
            doc = {
                "url": url,
                "title": extracted["title"],
                "text": extracted["text"],
                "lang_hint": extracted.get("lang_hint"),
            }
            pipeline.process(doc)
            processed += 1
        log.info("seed: processed %s fixture files", processed)
        return processed
    finally:
        session.close()
