# StockBroker — Claude Code Guide

## Overview
RSS feed aggregator for financial news. Fetches from RSS/HTML feeds, scores article sentiment with FinBERT, computes a rolling Market Sentiment Index (MSI), stores everything in PostgreSQL.

## Architecture
```
main.py                  — Entry point; inlines APScheduler (feed jobs + MSI job)
config.py                — GlobalConfig + FeedConfig dataclasses; load_config()
rss_feed/
  fetcher.py             — RSS/Atom parser (RFC 5005 pagination)
  html_fetcher.py        — HTML listing scraper; dispatches to SiteParser registry
  parser.py              — Article scraper → plain text (html2text + BeautifulSoup)
  scheduler.py           — Legacy APScheduler wrapper (unused; scheduler is in main.py)
  state.py               — FetchState: in-memory cache backed by DB
  storage.py             — Writes data/articles/<YYYY-MM-DD>/<HH-MM-SS>_<slug>.txt
  parsers/               — SiteParser registry + ABC; moneycontrol.py registered
db/
  connection.py          — get_connection() from config/database.yaml
  feeds.py               — CRUD: feeds table
  state.py               — CRUD: feed_state, seen_articles tables
  sentiment.py           — CRUD: article_sentiment, sentiment_index tables
  create_sentiment_index.py — create_schema() for sentiment_index
backtest/
  data.py                — get_nifty_prices(): yfinance fetch + CSV cache (data/nifty_cache.csv)
  correlation.py         — run_backtest() → BacktestResult; aligns MSI to Nifty daily returns
sentiment/
  base.py                — SentimentModel ABC; SentimentScore, ArticleSentiment dataclasses
  finbert.py             — FinBERT (ProsusAI/finbert, lazy-loaded)
  vader.py               — VADER (lightweight fallback)
  weights.py             — Feed name → source weight registry
  aggregator.py          — compute_index() → SentimentIndex
  scheduler_job.py       — compute_and_store_index() for APScheduler
  __init__.py            — Model registry + score_article()
config/
  feeds.yaml             — Global runtime settings + sentiment thresholds
  database.yaml          — PostgreSQL connection (host/port/db/user/password)
  docker-compose.yml     — postgres:16 container on localhost:5432
dashboard/
  app.py                 — Streamlit dashboard: MSI gauge, trend chart, recent articles
scripts/
  seed_feeds.py          — Upserts feeds from a YAML feeds: block into DB
  seed_state.py          — Migrates fetch_state.json → feed_state + seen_articles
  seed_sentiment.py      — Creates article_sentiment table
  seed_sentiment_index.py — Creates sentiment_index table
  score_articles.py      — Batch-scores saved .txt files not yet in article_sentiment
  run_backtest.py        — CLI: prints backtest report to stdout
```

## Feed Source Types
| `source_type` | Fetcher | Notes |
|---|---|---|
| `rss` | `fetcher.py → fetch_feed()` | Standard RSS/Atom |
| `html` | `html_fetcher.py → fetch_html_listing()` | Requires registered SiteParser |

Registered HTML parsers: `moneycontrol.com → MoneyControlParser`.
For new HTML feeds add a `SiteParser` subclass in `rss_feed/parsers/` and register in `rss_feed/parsers/__init__.py`.

## Key Behaviors
- Each feed fetches immediately on startup, then on its `frequency_minutes` interval.
- `last_fetched` state caps at 6 hours back by default — prevents fetching weeks of backlog after downtime. Override with `--from <ISO8601>`.
- Cross-feed dedup: `state.is_seen(url)` prevents saving the same article from overlapping feeds. Seen URLs pruned after 7 days.
- `fetch_full_article: true` → scrapes article URL with CSS selector cascade (`artText` for ET, `article-body`, etc.) before falling back to `<main>/<body>`.
- Scheduler job IDs keyed by feed URL, not name. `max_instances=1` prevents overlap.
- All timestamps UTC. Indian market open = `T03:30:00` UTC (9:00 AM IST).

## Database
```bash
docker compose -f config/docker-compose.yml up -d    # start
docker compose -f config/docker-compose.yml down     # stop (data preserved)
docker compose -f config/docker-compose.yml down -v  # stop + wipe
```
Connection: `localhost:5432` db=`stockbroker` user=`stockbroker` pw=`stockbroker_dev`. Override config path via `STOCKBROKER_DB_CONFIG` env var.

### Tables
| Table | Key columns |
|---|---|
| `feeds` | id, name, url, source_type, frequency_minutes, fetch_full_article, enabled, fetch_from |
| `feed_state` | feed_url (PK), last_fetched |
| `seen_articles` | article_url (PK), published_at |
| `article_sentiment` | article_url (UNIQUE), feed_name, published_at, sentiment_label, raw_score, confidence, source_weight, weighted_score, model, scored_at |
| `sentiment_index` | computed_at, score, label, article_count, window_hours, half_life_hours |

Schema creation: `feed_state`/`seen_articles`/`feeds` via their `create_schema()` calls; `article_sentiment` via `scripts/seed_sentiment.py`; `sentiment_index` via `scripts/seed_sentiment_index.py`.

### Managing feeds
```python
from db.feeds import upsert_feed, delete_feed, set_enabled
from config import FeedConfig

upsert_feed(FeedConfig(name="ET Markets", url="https://...", source_type="rss", frequency_minutes=15))
set_enabled("https://...", enabled=False)
delete_feed("https://...")
```

## Market Sentiment Index (MSI)
**Formula:** `MSI = Σ(raw_score × source_weight × decay) / Σ(source_weight × decay)`
**Decay:** `exp(-0.693 × age_hours / half_life_hours)`
**Labels:** >0.15 → BULLISH, <-0.15 → BEARISH, else NEUTRAL

Config in `config/feeds.yaml`:
```yaml
sentiment_window_hours: 6
sentiment_half_life_hours: 4
sentiment_index_interval_minutes: 15
```

## Running
```bash
python main.py                          # feed fetcher + MSI scheduler
streamlit run dashboard/app.py          # dashboard (separate terminal)
python scripts/run_backtest.py --from 2024-01-01 --to 2024-12-31   # backtest report
```

## Sentiment Models
Default: FinBERT (`ProsusAI/finbert`). Switch via env var:
```bash
STOCKBROKER_SENTIMENT_MODEL=vader python main.py
```
Add models in `sentiment/__init__.py` `_REGISTRY` dict — no other file changes needed.

## Current State

### Working end-to-end
- Feed fetching (RSS + Moneycontrol HTML) running on schedule
- FinBERT scoring articles and writing to `article_sentiment`
- MSI computed every 15 min and written to `sentiment_index`
- VADER available as fallback via `STOCKBROKER_SENTIMENT_MODEL=vader`
- Streamlit dashboard at `dashboard/app.py` (MSI gauge, 24 h trend, article table)
- Backtesting (Phase 7) — `backtest/` module; CLI via `scripts/run_backtest.py`; dashboard Backtest tab (scatter + bar charts, per-day table)

### Known issues / intentional gaps
- Reuters (`feeds.reuters.com`), Business Standard, and IMF feeds 
  disabled in DB — blocked by upstream servers (403/Cloudflare)
- No test suite
- `rss_feed/scheduler.py` is legacy/unused — scheduler lives in main.py

### Not yet built
- Alerts (Phase 6) — Telegram bot on sentiment threshold crossings
- Broker integration (Phase 8) — Zerodha Kite Connect

### Data on disk
- Articles: `data/articles/<YYYY-MM-DD>/` as .txt files
- Sentiment scores: `article_sentiment` table in DB
- MSI history: `sentiment_index` table in DB

## Notes for Claude
- Python 3.9+. No test suite.
- `config.py` (root) is the shared config module — not inside `rss_feed/`.
- `db/` is the only module that touches psycopg2. Nothing else connects to the DB directly.
- `config/feeds.yaml` has only the `global:` block. All feeds are in the `feeds` table.
- Scheduler is inlined in `main.py` — both feed jobs and MSI job share one `BlockingScheduler`.
- `rss_feed/state.py` uses DB only; `state_file` in feeds.yaml is unused.
- See `CLAUDE_FEEDS.md` for the full feed source list and source weight tiers.

## Coding Rules
1. **Think first** — state assumptions explicitly; ask if unclear; name the tradeoff if there is one.
2. **Minimum code** — no features beyond the ask; no abstractions for single-use code; no speculative error handling.
3. **Surgical edits** — touch only what the task requires; clean up orphans YOUR change creates; don't refactor adjacent code.
4. **Verify** — define a success condition before writing code; confirm it's met before declaring done.
