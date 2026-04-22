"""Engine & session factory. Reads DB URL from settings on first access."""
from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings
from app.storage.models import Base

_engine: Engine | None = None
_SessionLocal: sessionmaker[Session] | None = None


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        connect_args = {}
        if settings.db_url.startswith("sqlite"):
            connect_args = {"check_same_thread": False}
        _engine = create_engine(settings.db_url, future=True, connect_args=connect_args)
    return _engine


def get_sessionmaker() -> sessionmaker[Session]:
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(bind=get_engine(), autoflush=False, expire_on_commit=False)
    return _SessionLocal


def init_db() -> None:
    Base.metadata.create_all(bind=get_engine())


def reset_engine(new_url: str | None = None) -> None:
    """Used by tests to bind a fresh sqlite file."""
    global _engine, _SessionLocal
    if new_url is not None:
        settings.db_url = new_url
    _engine = None
    _SessionLocal = None


def SessionLocal() -> Session:
    return get_sessionmaker()()
