"""FastAPI app entrypoint."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.api.dashboard import router as dashboard_router
from app.api.routes import router as api_router
from app.config import settings
from app.storage.db import init_db

log = logging.getLogger("dataforge")


@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ARG001
    init_db()
    if settings.seed_on_startup:
        try:
            from app.seed import seed_if_empty

            seed_if_empty()
        except Exception as exc:  # noqa: BLE001
            log.warning("seed_if_empty failed: %s", exc)
    yield


# Disable FastAPI's default Swagger/Redoc routes so our /docs endpoint is free.
app = FastAPI(
    title="DataForge",
    version="0.1.0",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
    openapi_url="/openapi.json",
)

_static_dir = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=str(_static_dir)), name="static")

app.include_router(dashboard_router)
app.include_router(api_router)
