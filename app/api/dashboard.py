"""Jinja2 HTMX dashboard."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.storage.db import SessionLocal
from app.storage.repo import Repo

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

router = APIRouter()


@router.get("/", response_class=HTMLResponse)
def dashboard(request: Request) -> HTMLResponse:
    session = SessionLocal()
    try:
        repo = Repo(session)
        stats = repo.stats()
        docs = repo.list_documents(limit=10, offset=0)
        doc_rows = [
            {
                "id": d.id,
                "url": d.url,
                "title": d.title or d.url,
                "lang": d.lang or "?",
                "n_tokens": d.n_tokens,
                "source_domain": d.source_domain or "",
                "created_at": d.created_at.strftime("%Y-%m-%d %H:%M:%S") if d.created_at else "",
            }
            for d in docs
        ]
        return templates.TemplateResponse(
            request,
            "dashboard.html",
            {
                "title": "DataForge",
                "stats": stats,
                "docs": doc_rows,
            },
        )
    finally:
        session.close()


@router.get("/fragments/docs", response_class=HTMLResponse)
def docs_fragment(request: Request, limit: int = 10) -> HTMLResponse:
    session = SessionLocal()
    try:
        repo = Repo(session)
        docs = repo.list_documents(limit=limit, offset=0)
        doc_rows = [
            {
                "id": d.id,
                "url": d.url,
                "title": d.title or d.url,
                "lang": d.lang or "?",
                "n_tokens": d.n_tokens,
                "source_domain": d.source_domain or "",
                "created_at": d.created_at.strftime("%Y-%m-%d %H:%M:%S") if d.created_at else "",
            }
            for d in docs
        ]
        return templates.TemplateResponse(request, "docs.html", {"docs": doc_rows})
    finally:
        session.close()
