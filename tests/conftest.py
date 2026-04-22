"""Pytest fixtures: mock HTTP transport, fresh sqlite, TestClient, repo, pipeline."""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Callable

# Force eager Celery before any celery_app import.
os.environ["CELERY_TASK_ALWAYS_EAGER"] = "1"

# Ensure project root is importable (pyproject install handles this for editable mode,
# but this fallback keeps tests robust when run from a fresh checkout).
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import httpx
import pytest
from fastapi.testclient import TestClient

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"

# Mapping of URL paths -> fixture file. Extend as needed.
_URL_TO_FIXTURE: dict[str, str] = {
    "/": "index.html",
    "/index": "index.html",
    "/robots.txt": "robots.txt",
    "/clean": "page_clean.html",
    "/boilerplate": "page_boilerplate.html",
    "/french": "page_french.html",
    "/short": "page_short.html",
    "/toxic": "page_toxic.html",
    "/dup_a": "page_dup_a.html",
    "/dup_b": "page_dup_b.html",
    "/paraphrase": "page_paraphrase.html",
}


def _build_transport(
    *,
    extra_routes: dict[str, Callable[[httpx.Request], httpx.Response]] | None = None,
) -> httpx.MockTransport:
    extra_routes = extra_routes or {}

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path or "/"

        if path in extra_routes:
            return extra_routes[path](request)

        if path == "/timeout":
            raise httpx.ConnectTimeout("simulated timeout", request=request)
        if path == "/boom":
            return httpx.Response(500, text="internal error")
        if path == "/missing":
            return httpx.Response(404, text="not found")

        fixture = _URL_TO_FIXTURE.get(path)
        if fixture is None:
            return httpx.Response(404, text=f"no fixture for {path}")
        body = (FIXTURES_DIR / fixture).read_bytes()
        content_type = "text/plain" if fixture.endswith(".txt") else "text/html; charset=utf-8"
        return httpx.Response(200, content=body, headers={"content-type": content_type})

    return httpx.MockTransport(handler)


@pytest.fixture
def httpx_mock_transport() -> httpx.MockTransport:
    return _build_transport()


@pytest.fixture
def make_mock_transport():
    """Parametrizable factory for custom MockTransport routes."""

    def factory(extra_routes=None) -> httpx.MockTransport:
        return _build_transport(extra_routes=extra_routes)

    return factory


@pytest.fixture
def mock_client(httpx_mock_transport) -> httpx.Client:
    return httpx.Client(transport=httpx_mock_transport, base_url="http://example.test")


@pytest.fixture
def tmp_db_url(tmp_path) -> str:
    path = tmp_path / "dataforge_test.db"
    return f"sqlite:///{path.as_posix()}"


@pytest.fixture(autouse=True)
def _isolate_state(tmp_db_url, monkeypatch):
    """Give each test a fresh sqlite file, reset in-memory singletons & metrics."""
    # Rebind DB.
    from app.config import settings
    from app.storage import db as dbmod

    monkeypatch.setattr(settings, "db_url", tmp_db_url)
    monkeypatch.setattr(settings, "seed_on_startup", False)
    dbmod.reset_engine(tmp_db_url)
    dbmod.init_db()

    # Reset task-level pipeline state.
    from app.crawler import tasks as tasks_mod

    tasks_mod.reset_pipeline()
    tasks_mod.set_http_client(None)

    # Reset Prometheus counters so cross-test asserts are stable.
    from app import metrics as metrics_mod

    for metric in [
        metrics_mod.crawl_requests_total,
        metrics_mod.docs_accepted_total,
        metrics_mod.docs_rejected_total,
        metrics_mod.crawl_duration_seconds,
    ]:
        try:
            metric.clear()
        except Exception:  # noqa: BLE001
            pass

    yield

    tasks_mod.reset_pipeline()
    tasks_mod.set_http_client(None)


@pytest.fixture
def repo():
    from app.storage.db import SessionLocal
    from app.storage.repo import Repo

    session = SessionLocal()
    try:
        yield Repo(session)
    finally:
        session.close()


@pytest.fixture
def pipeline(repo):
    from app.pipeline import Pipeline, default_filters

    return Pipeline(filters=default_filters(), repo=repo)


@pytest.fixture
def client(httpx_mock_transport):
    """FastAPI TestClient. Also installs the mock transport into the crawler tasks."""
    import httpx

    from app.crawler import tasks as tasks_mod
    from app.main import app

    tasks_mod.set_http_client(
        httpx.Client(transport=httpx_mock_transport, base_url="http://example.test")
    )
    with TestClient(app) as c:
        yield c
    tasks_mod.set_http_client(None)


@pytest.fixture
def fixture_html():
    def load(name: str) -> str:
        return (FIXTURES_DIR / name).read_text(encoding="utf-8")

    return load
