"""Prometheus metrics."""
from __future__ import annotations

from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Histogram,
    generate_latest,
)

# Use a dedicated registry so tests don't collide with defaults.
registry = CollectorRegistry()

crawl_requests_total = Counter(
    "crawl_requests_total",
    "Total crawl requests by status",
    labelnames=("status",),
    registry=registry,
)

docs_accepted_total = Counter(
    "docs_accepted_total",
    "Total documents accepted",
    registry=registry,
)

docs_rejected_total = Counter(
    "docs_rejected_total",
    "Total documents rejected by filter",
    labelnames=("filter",),
    registry=registry,
)

crawl_duration_seconds = Histogram(
    "crawl_duration_seconds",
    "Crawl duration per URL",
    registry=registry,
    buckets=(0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)


def render() -> tuple[bytes, str]:
    return generate_latest(registry), CONTENT_TYPE_LATEST
