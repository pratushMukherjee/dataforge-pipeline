"""Celery task tests (always eager)."""
from __future__ import annotations

import httpx
import pytest

from app.crawler import tasks as tasks_mod
from app.crawler.tasks import crawl_url
from app.storage.db import SessionLocal
from app.storage.models import CrawlJob, JobStatus


def test_crawl_url_eager_success(httpx_mock_transport):
    tasks_mod.set_http_client(
        httpx.Client(transport=httpx_mock_transport, base_url="http://example.test")
    )
    try:
        result = crawl_url.delay("http://example.test/clean")
        got = result.get(timeout=5)
        assert got["accepted"] is True, got
        assert got["doc"]["url"] == "http://example.test/clean"

        session = SessionLocal()
        try:
            job = session.query(CrawlJob).filter_by(url="http://example.test/clean").one()
            assert job.status == JobStatus.done
            assert job.finished_at is not None
        finally:
            session.close()
    finally:
        tasks_mod.set_http_client(None)


def test_crawl_url_failed_fetch_records_error(make_mock_transport):
    # A transport that returns 404 for the URL.
    transport = make_mock_transport({})  # default handler treats unknown paths as 404
    tasks_mod.set_http_client(
        httpx.Client(transport=transport, base_url="http://example.test")
    )
    try:
        result = crawl_url.delay("http://example.test/does_not_exist")
        got = result.get(timeout=5)
        assert got["accepted"] is False

        session = SessionLocal()
        try:
            job = (
                session.query(CrawlJob)
                .filter_by(url="http://example.test/does_not_exist")
                .one()
            )
            assert job.status == JobStatus.error
            assert job.error_msg is not None
        finally:
            session.close()
    finally:
        tasks_mod.set_http_client(None)
