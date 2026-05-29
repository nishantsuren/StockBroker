# StockBroker

A scheduled RSS feed aggregator for financial news. Fetches articles from configurable feeds on a recurring interval, optionally scrapes full article content, and saves everything as plain-text files organized by date.

## Features

- Polls multiple RSS/Atom feeds on independent schedules
- Optionally fetches and extracts full article body from the source URL
- Deduplicates articles across restarts using a persistent state file
- Saves articles as `data/articles/<YYYY-MM-DD>/<HH-MM-SS>_<title>.txt`
- Structured logging to stdout and/or a log file
- Enable/disable individual feeds without removing them from config
- Replay from any past date via `--from` CLI flag or per-feed `fetch_from` seed

## Requirements

- Python 3.9+

## Setup

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Usage

```bash
python main.py
```

By default, configuration is read from `config/feeds.yaml`. Override with the `STOCKBROKER_CONFIG` environment variable:

```bash
STOCKBROKER_CONFIG=/path/to/my_feeds.yaml python main.py
```

Press `Ctrl+C` to stop.

### Replaying from a specific date

Use `--from` to override saved state and re-fetch from a past datetime (naive datetimes are treated as UTC):

```bash
# Replay all feeds from 1 Jan 2024
python main.py --from 2024-01-01T00:00:00

# Replay a single feed by name
python main.py --from 2024-01-01T00:00:00 --feed "MoneyControl Business"

# Replay multiple specific feeds
python main.py --from 2024-01-01T00:00:00 --feed "Reuters Top News" --feed "Yahoo Finance"
```

After the run the state file is updated to the latest article fetched, so subsequent scheduled runs resume from there normally.

## Configuration

Edit `config/feeds.yaml`:

```yaml
global:
  output_dir: "data/articles"      # where articles are saved
  state_file: "state/fetch_state.json"
  log_level: "INFO"                # DEBUG, INFO, WARNING, ERROR
  log_file: "logs/rss_feed.log"    # omit to log to stdout only

feeds:
  - name: "Reuters Top News"
    url: "https://feeds.reuters.com/reuters/topNews"
    frequency_minutes: 15          # how often to poll
    fetch_full_article: true       # scrape full body from article URL
```

### Feed options

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `name` | string | — | Display name used in logs and job IDs |
| `url` | string | — | RSS or Atom feed URL |
| `frequency_minutes` | int | — | Poll interval in minutes |
| `fetch_full_article` | bool | `true` | Whether to scrape the full article body |
| `enabled` | bool | `true` | Set to `false` to skip this feed without removing it |
| `fetch_from` | datetime | — | ISO 8601 seed date; applied on first run only (when no saved state exists for this URL). Use `--from` CLI flag for explicit replay. |

## Output format

Each article is saved as a `.txt` file:

```
Title:  Fed signals rate cut amid cooling inflation
Author: John Smith
Date:   2024-01-15 14:32:00 UTC
URL:    https://example.com/article
------------------------------------------------------------------------

Full article text here...
```

## Project Structure

```
main.py              — Entry point
rss_feed/
  config.py          — Config dataclasses and YAML loader
  fetcher.py         — Feed fetching with pagination support
  parser.py          — Article scraping and plain-text formatting
  scheduler.py       — APScheduler wrapper
  state.py           — Persistent last-fetched state
  storage.py         — Article file writer
config/feeds.yaml    — Feed configuration
data/articles/       — Saved articles (auto-created)
state/               — Fetch state (auto-created)
logs/                — Log files (auto-created)
```
