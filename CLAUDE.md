# StockBroker — Claude Code Guide

## Project Overview
RSS feed aggregator for financial news. Periodically fetches articles from configured feeds, optionally scrapes full article content, and saves them as plain-text files organized by date.

## Architecture

```
main.py               — Entry point: loads config, bootstraps state, starts scheduler
rss_feed/
  config.py           — YAML config loader (AppConfig, FeedConfig, GlobalConfig dataclasses)
  fetcher.py          — RSS/Atom feed parser with RFC 5005 pagination support
  parser.py           — Full-article HTML scraper → plain text (html2text + BeautifulSoup)
  scheduler.py        — APScheduler wrapper (BlockingScheduler, one job per feed)
  state.py            — FetchState: persists last-fetched datetime per URL as JSON
  storage.py          — Saves articles to data/articles/<YYYY-MM-DD>/<HH-MM-SS>_<slug>.txt
config/feeds.yaml     — Feed definitions and global settings
state/fetch_state.json — Auto-generated; tracks last-fetched timestamps
data/articles/        — Auto-generated; output directory for saved articles
logs/rss_feed.log     — Auto-generated log file
```

## Key Behaviors
- On startup, each feed is fetched immediately, then on its `frequency_minutes` interval.
- Articles already seen (published before `last_fetched`) are skipped via `FetchState`.
- `fetch_full_article: true` triggers an HTTP GET to the article URL; the scraper tries a cascade of CSS selectors before falling back to `<main>` / `<body>`.
- Filenames are collision-safe: if a slug already exists, a `_N` counter is appended.
- Scheduler runs in UTC; `max_instances=1` prevents overlapping runs per feed.

## Running the Project
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python main.py
# Override config path:
STOCKBROKER_CONFIG=config/feeds.yaml python main.py
```

## Adding a Feed
Edit `config/feeds.yaml` — add an entry under `feeds:`:
```yaml
- name: "My Feed"
  url: "https://example.com/feed.rss"
  frequency_minutes: 30
  fetch_full_article: true
```

## Dependencies
- `feedparser` — RSS/Atom parsing
- `requests` / `beautifulsoup4` / `lxml` / `html2text` — article scraping
- `APScheduler` — scheduling
- `pyyaml` — config loading

## Notes for Claude
- No test suite exists yet.
- Python 3.9+ required.
- The `data/`, `logs/`, and `state/` directories are gitignored and auto-created at runtime.
