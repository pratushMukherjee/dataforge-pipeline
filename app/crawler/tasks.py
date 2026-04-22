"""Celery tasks for crawling + pipeline."""
from __future__ import annotations

import time
from typing import Any

import httpx
from celery import shared_task

from app.config import settings
from app.crawler.extractor import extract
from app.crawler.fetcher import Fetcher
from app.crawler.robots import RobotsCache
from app.metrics import (
    crawl_duration_seconds,
    crawl_requests_total,
    docs_accepted_total,
    docs_rejected_total,
)
from app.pipeline import Pipeline, default_filters
from app.storage.db import SessionLocal
from app.storage.models import JobStatus
from app.storage.repo import Repo

# Lazy shared pipeline state (MinHash LSH + semantic corpus) — resets per process.
_pipeline_singleton: Pipeline | None = None
_http_client: httpx.Client | None = None


def _get_http_client() -> httpx.Client:
    global _http_client
    if _http_client is None:
        _http_client = httpx.Client(timeout=5.0)
    return _http_client


def set_http_client(client: httpx.Client | None) -> None:
    """Used by tests to inject a MockTransport-backed client."""
    global _http_client
    _http_client = client


def _new_pipeline(repo: Repo) -> Pipeline:
    return Pipeline(filters=default_filters(), repo=repo)


def get_pipeline(repo: Repo) -> Pipeline:
    global _pipeline_singleton
    if _pipeline_singleton is None:
        _pipeline_singleton = _new_pipeline(repo)
    else:
        _pipeline_singleton.repo = repo
    return _pipeline_singleton


def reset_pipeline() -> None:
    global _pipeline_singleton
    _pipeline_singleton = None


@shared_task(name="app.crawler.tasks.crawl_url", bind=True)
def crawl_url(self, url: str) -> dict[str, Any]:  # noqa: ARG001
    start = time.monotonic()
    session = SessionLocal()
    repo = Repo(session)
    job = repo.create_job(url, status=JobStatus.running)

    try:
        client = _get_http_client()
        robots = RobotsCache(user_agent=settings.user_agent)
        fetcher = Fetcher(client=client, robots=robots, user_agent=settings.user_agent)
        result = fetcher.fetch(url)

        status_label = "ok" if result.get("status") == 200 else (result.get("error") or "error")
        crawl_requests_total.labels(status=str(status_label)).inc()

        if result.get("status") != 200 or not result.get("content"):
            repo.update_job(
                job.id,
                status=JobStatus.error,
                error_msg=str(result.get("error") or f"status={result.get('status')}"),
                finished=True,
            )
            return {
                "job_id": job.id,
                "accepted": False,
                "error": result.get("error"),
                "status": result.get("status"),
            }

        extracted = extract(result["content"], url)
        doc = {
            "url": url,
            "title": extracted["title"],
            "text": extracted["text"],
            "lang_hint": extracted.get("lang_hint"),
        }

        pipeline = get_pipeline(repo)
        outcome = pipeline.process(doc)

        if outcome["accepted"]:
            docs_accepted_total.inc()
        else:
            reasons = outcome.get("reasons") or []
            if reasons:
                first = reasons[0].split(":", 1)[0]
                docs_rejected_total.labels(filter=first).inc()
            else:
                docs_rejected_total.labels(filter="unknown").inc()

        repo.update_job(job.id, status=JobStatus.done, finished=True)

        return {
            "job_id": job.id,
            "accepted": outcome["accepted"],
            "reasons": outcome.get("reasons", []),
            "doc": outcome.get("doc"),
        }
    except Exception as exc:  # noqa: BLE001
        repo.update_job(job.id, status=JobStatus.error, error_msg=str(exc), finished=True)
        crawl_requests_total.labels(status="exception").inc()
        return {"job_id": job.id, "accepted": False, "error": str(exc)}
    finally:
        crawl_duration_seconds.observe(time.monotonic() - start)
        session.close()
