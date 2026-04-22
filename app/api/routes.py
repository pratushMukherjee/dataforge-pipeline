"""API routes: /crawl /docs /jobs /stats /metrics."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query, Response
from pydantic import BaseModel

from app.metrics import render
from app.storage.db import SessionLocal
from app.storage.repo import Repo

router = APIRouter()


class CrawlRequest(BaseModel):
    url: str


@router.post("/crawl")
def post_crawl(req: CrawlRequest) -> dict[str, Any]:
    # Import inside function to avoid circular imports at app startup time.
    from app.crawler.tasks import crawl_url

    async_result = crawl_url.delay(req.url)
    return {"job_id": str(async_result.id), "url": req.url}


@router.get("/docs")
def get_docs(limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0)) -> list[dict[str, Any]]:
    session = SessionLocal()
    try:
        repo = Repo(session)
        docs = repo.list_documents(limit=limit, offset=offset)
        return [
            {
                "id": d.id,
                "url": d.url,
                "title": d.title,
                "lang": d.lang,
                "n_tokens": d.n_tokens,
                "source_domain": d.source_domain,
                "created_at": d.created_at.isoformat() if d.created_at else None,
                "status": d.status.value if hasattr(d.status, "value") else str(d.status),
            }
            for d in docs
        ]
    finally:
        session.close()


@router.get("/jobs")
def get_jobs(limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0)) -> list[dict[str, Any]]:
    session = SessionLocal()
    try:
        repo = Repo(session)
        jobs = repo.list_jobs(limit=limit, offset=offset)
        return [
            {
                "id": j.id,
                "url": j.url,
                "status": j.status.value if hasattr(j.status, "value") else str(j.status),
                "error_msg": j.error_msg,
                "created_at": j.created_at.isoformat() if j.created_at else None,
                "finished_at": j.finished_at.isoformat() if j.finished_at else None,
            }
            for j in jobs
        ]
    finally:
        session.close()


@router.get("/stats")
def get_stats() -> dict[str, Any]:
    session = SessionLocal()
    try:
        repo = Repo(session)
        return repo.stats()
    finally:
        session.close()


@router.get("/metrics")
def get_metrics() -> Response:
    payload, content_type = render()
    return Response(content=payload, media_type=content_type)
