# CLAUDE.md — DataForge

Purpose: distributed web-crawler + data-quality pipeline for LLM training data preparation.

## Architecture

```
URL Frontier  ->  Fetcher (robots.txt + retry)
                       |
                       v
                   Extractor (BeautifulSoup)
                       |
                       v
               +-------+--------+
               |  Filter chain  |
               |  1. language   |
               |  2. length     |
               |  3. toxicity   |
               |  4. minhash    |
               |  5. semantic   |
               +-------+--------+
                       |
                       v
                  SQLite / Postgres
                       |
                FastAPI + Jinja HTMX dashboard
                   Prometheus /metrics
```

## Filter chain (order matters)

1. `language` — rejects non-English early; cheapest semantic signal.
2. `length` — rejects too-short or too-long docs (token count).
3. `toxicity` — keyword placeholder; swap with a real classifier.
4. `minhash_dedup` — MinHash + LSH near-duplicate catch (lexical).
5. `semantic_dedup` — TF-IDF + cosine paraphrase catch (semantic).

Cheaper filters run first so expensive dedup sees a small, clean stream.

## Adding a new filter

1. Create a class in `app/filters/<your_filter>.py` inheriting `Filter`.
2. Implement `check(doc) -> (passed, reason)`.
3. Register it in `app.pipeline.default_filters()` at the right position.

Example:

```python
from app.filters.base import Filter

class MyFilter(Filter):
    name = "my_filter"

    def check(self, doc):
        return True, ""
```

## Celery: eager vs broker

- Default (`CELERY_TASK_ALWAYS_EAGER=true`) runs tasks inline — no Redis needed.
- Production profile (`docker compose --profile production up`) runs a real worker with Redis broker + Postgres backend.
- Tests force eager in `tests/conftest.py` before importing `app.celery_app`.

## Test fixture pattern

- HTML fixtures live in `tests/fixtures/`.
- `conftest.py` builds an `httpx.MockTransport` mapping URL paths to fixture files.
- `tests/conftest.py::client` injects that transport into `app.crawler.tasks` so `POST /crawl` on the TestClient runs end-to-end without network.
- Each test gets a fresh sqlite via `tmp_db_url` + `reset_engine`, plus task-level state reset so MinHash LSH doesn't leak between tests.

## Configuration

Env vars (see `.env.example`):

- `DB_URL`, `BROKER_URL`, `CELERY_TASK_ALWAYS_EAGER`
- `MIN_TOKENS`, `MAX_TOKENS`
- `MINHASH_THRESHOLD`, `SEMANTIC_THRESHOLD`
- `ACCEPTED_LANGUAGES`, `USER_AGENT`, `PER_DOMAIN_DELAY_SEC`

## Extension notes

- `SemanticDedupFilter` uses scikit-learn TF-IDF + cosine. If `COHERE_API_KEY` is set, swap in real Cohere embeddings via a small adapter.
- `MinHashDedupFilter` persists signatures to the `dedup_hashes` table for offline reindexing.
