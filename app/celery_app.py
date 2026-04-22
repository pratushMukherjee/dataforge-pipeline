"""Celery app. Defaults to eager so Redis is not required for dev/tests."""
from __future__ import annotations

import os

from celery import Celery

from app.config import settings


def _as_bool(val: str | bool | None, default: bool = True) -> bool:
    if val is None:
        return default
    if isinstance(val, bool):
        return val
    return str(val).strip().lower() in {"1", "true", "yes", "on", "y", "t"}


_always_eager = _as_bool(
    os.environ.get("CELERY_TASK_ALWAYS_EAGER"), default=settings.celery_task_always_eager
)

celery = Celery(
    "dataforge",
    broker=settings.broker_url,
    backend="cache+memory://",
)

celery.conf.update(
    task_always_eager=_always_eager,
    task_eager_propagates=True,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    broker_connection_retry_on_startup=True,
)

celery.autodiscover_tasks(["app.crawler"])

# Explicit import keeps eager tasks registered when autodiscover fails.
import app.crawler.tasks  # noqa: E402,F401
