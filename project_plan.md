# DataForge Project Plan

## Goal

Build a realistic distributed web-crawler + data-quality pipeline for LLM
training data preparation, with observable metrics and a live dashboard.
Target reader: Cohere SWE Intern reviewer.

## Non-goals

- Full coverage of all politeness rules (sitemaps, crawl-delay header).
- Production-grade toxicity classifier.
- Real embedding model in the default install (scikit-learn TF-IDF instead
  to keep Python 3.14 installs clean without PyTorch).

## Pipeline stages

1. URL frontier with per-domain polite delay.
2. HTTP fetcher with robots.txt + retry.
3. BeautifulSoup content extractor (strips nav, footer, aside, scripts,
   styles; keeps h1-h3 and p).
4. Filter chain:
   1. Language (langdetect, deterministic seed).
   2. Length (token count window).
   3. Toxicity (keyword heuristic — swap-in point).
   4. MinHash + LSH near-duplicate.
   5. TF-IDF + cosine semantic dedup.
5. SQLAlchemy persistence (SQLite default, Postgres-ready).

## Filter-chain order rationale

- Language before dedup: we waste no work hashing non-English docs if the
  target corpus is English-only. Lang detection is cheap.
- Length before toxicity and dedup: sub-threshold docs are noise.
- MinHash before semantic: MinHash is O(sig_size) per comparison with LSH
  bucketing, so it shrinks the pool before the quadratic TF-IDF cosine
  compare (which also gets more expensive as the corpus grows).
- Semantic last: it catches paraphrases that MinHash misses because low
  lexical overlap yet high TF-IDF unigram+bigram similarity.

## Thresholds

- `MINHASH_THRESHOLD=0.8` — typical value for MinHash near-dup work.
- `SEMANTIC_THRESHOLD=0.85` — chosen so the handcrafted paraphrase fixture
  reliably trips semantic dedup. In production one would sweep this on a
  labeled set. Value is configurable via env.

## Storage model

- `Document` — accepted docs with minhash signature bytes.
- `CrawlJob` — tracks queued / running / done / error.
- `FilterResult` — one row per (url, filter_name) for observability.
- `DedupHash` — persistent LSH signatures for reindexing.

## Deployment profiles

- Default: sqlite + eager Celery — no infra.
- Production compose profile: Postgres + Redis + worker + web.

## Follow-ups (out of scope here)

- Distributed frontier via Redis sorted sets.
- Real Cohere embeddings for semantic dedup.
- Content-hash dedup at fetch time (blake3 of normalized text).
- Sitemap-aware seeding and adaptive rate limiting from Retry-After.
- Benchmark harness on CommonCrawl slice.
