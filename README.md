# DataForge

Distributed web-crawler + data-quality pipeline for LLM training data preparation.
Polite fetch, robust extraction, and a five-stage filter chain that catches
non-English, off-length, unsafe, near-duplicate, and paraphrased content before
the corpus ever hits disk. FastAPI + HTMX dashboard, Prometheus metrics,
Celery task queue (eager by default, Redis-ready for production).

## Architecture

```
+-----------------+       +-----------------+       +-----------------+
| URL frontier    | --->  | Fetcher         | --->  | Extractor       |
| - polite delay  |       | - robots.txt    |       | - BeautifulSoup |
| - dedupe URLs   |       | - retry 5xx     |       | - strip chrome  |
+-----------------+       +-----------------+       +-----------------+
                                                             |
                                                             v
             +---------------------------------------------------------------+
             |                         Filter chain                          |
             |  language  ->  length  ->  toxicity  ->  MinHash  ->  TF-IDF  |
             +---------------------------------------------------------------+
                                                             |
                                                             v
                +-------------------+         +-------------------+
                | SQLite / Postgres | <-----> | FastAPI + HTMX UI |
                +-------------------+         +-------------------+
                                                             |
                                                             v
                                              +-----------------------+
                                              |  Prometheus /metrics  |
                                              +-----------------------+
```

## Features

- URL frontier with per-domain polite delay and URL dedup.
- Fetcher with robots.txt cache, 3x exponential retry, 5s timeout.
- BeautifulSoup extractor that strips `<script>`, `<style>`, `<nav>`,
  `<footer>`, `<aside>`, `<form>` and keeps `<h1>`-`<h3>` + `<p>`.
- Filter chain:
  - Language (langdetect, seeded).
  - Length (token count window).
  - Toxicity (keyword heuristic, pluggable).
  - MinHash + LSH near-duplicate (datasketch).
  - TF-IDF + cosine semantic dedup (scikit-learn).
- SQLAlchemy 2.0 models: `Document`, `CrawlJob`, `FilterResult`, `DedupHash`.
- Celery task: `crawl_url` runs the whole flow; always-eager by default.
- FastAPI: `/crawl`, `/docs`, `/jobs`, `/stats`, `/metrics`, `/`.
- Jinja2 + HTMX dashboard with auto-refreshing recent-docs table.
- Prometheus metrics: `crawl_requests_total`, `docs_accepted_total`,
  `docs_rejected_total{filter}`, `crawl_duration_seconds`.

## Quickstart

```bash
cd dataforge
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[test]"   # Windows
# .venv/bin/python -m pip install -e ".[test]"     # Linux/macOS
.venv/Scripts/python -m uvicorn app.main:app --port 8001
```

Dashboard: http://127.0.0.1:8001/
Stats JSON: http://127.0.0.1:8001/stats
Metrics:   http://127.0.0.1:8001/metrics

On first run the pipeline seeds itself from the bundled fixtures so the
dashboard has non-zero numbers immediately.

## Docker Compose

Development (sqlite + eager Celery, only web container):

```bash
docker compose --profile default up --build
```

Production (Redis broker, Postgres backend, worker + web):

```bash
docker compose --profile production up --build
```

## Configuration

Copy `.env.example` to `.env`. All keys:

| Key | Default | Meaning |
| --- | --- | --- |
| `DB_URL` | `sqlite:///./dataforge.db` | SQLAlchemy URL |
| `BROKER_URL` | `memory://` | Celery broker |
| `CELERY_TASK_ALWAYS_EAGER` | `true` | Run Celery inline |
| `MIN_TOKENS` | `50` | Length lower bound |
| `MAX_TOKENS` | `5000` | Length upper bound |
| `MINHASH_THRESHOLD` | `0.8` | Jaccard threshold |
| `SEMANTIC_THRESHOLD` | `0.85` | Cosine threshold |
| `ACCEPTED_LANGUAGES` | `["en"]` | Language whitelist |
| `USER_AGENT` | `DataForgeBot/0.1` | Crawler UA |
| `PER_DOMAIN_DELAY_SEC` | `1.0` | Politeness delay |
| `SEED_ON_STARTUP` | `true` | Seed from fixtures |

## Running tests

```bash
.venv/Scripts/python -m pytest -q
```

No network access. Fixtures are served through `httpx.MockTransport`.
Celery runs eager.

## Filter chain: rejection reasons

| Filter | Reason string | Meaning |
| --- | --- | --- |
| `language` | `lang=fr` | Detected language not in whitelist |
| `length`   | `tokens=23` | Token count outside `[MIN, MAX]` |
| `toxicity` | `banned_word=<w>` | Placeholder keyword match |
| `minhash_dedup` | `near_dup_jaccard=0.92` | MinHash LSH neighbor |
| `semantic_dedup` | `semantic_sim=0.91` | TF-IDF cosine above threshold |

## Extension points

- Swap `ToxicityFilter` for a real classifier (e.g. Detoxify, Cohere moderation).
- Replace TF-IDF in `SemanticDedupFilter` with Cohere `embed-english-v3` when
  `COHERE_API_KEY` is set.
- Move the frontier to Redis sorted sets for multi-worker distribution.
- Add sitemap-aware seeding and adaptive rate limits from `Retry-After`.

## License

MIT.
