# StockBroker

Financial news aggregator with sentiment scoring and a Market Sentiment Index (MSI) dashboard.

- Polls RSS and HTML feeds on configurable schedules
- Scores each article with FinBERT (financial NLP) to produce a sentiment score
- Computes a rolling weighted MSI every 15 minutes from recent article scores
- Stores feed state, scores, and index snapshots in PostgreSQL
- Visualises the MSI and article scores in a Streamlit dashboard

---

## Prerequisites

- Python 3.9+
- Docker (for PostgreSQL)

---

## First-time setup

### 1. Create virtual environment and install dependencies

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Start the database

```bash
docker compose -f config/docker-compose.yml up -d
```

Connection details (set in `config/database.yaml`):
- Host: `localhost:5432`
- Database / User: `stockbroker`
- Password: `stockbroker_dev`

### 3. Create database tables

Run each migration script once:

```bash
python scripts/seed_sentiment.py        # article_sentiment table
python scripts/seed_sentiment_index.py  # sentiment_index table
```

The `feeds`, `feed_state`, and `seen_articles` tables are created automatically on first run.

### 4. Seed feeds into the database

Feeds are stored in the database, not in `config/feeds.yaml`. Use a temporary YAML file with a `feeds:` block and run:

```bash
python scripts/seed_feeds.py --config path/to/my_feeds.yaml
```

Or add feeds directly from Python:

```python
from db.feeds import upsert_feed
from config import FeedConfig

upsert_feed(FeedConfig(
    name="ET Markets",
    url="https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
    source_type="rss",
    frequency_minutes=15,
    fetch_full_article=False,
    enabled=True,
))
```

---

## Running

Open two terminals (both with the venv active):

```bash
# Terminal 1 — feed fetcher + MSI scheduler
python main.py

# Terminal 2 — Streamlit dashboard
streamlit run dashboard/app.py
```

The dashboard opens at `http://localhost:8501`.

Press `Ctrl+C` in either terminal to stop.

---

## CLI flags

### Replay from a past date

Use `--from` to re-fetch articles starting from a specific datetime (UTC):

```bash
# Replay all feeds from a given time
python main.py --from 2026-06-10T03:30:00

# Replay a single feed by name
python main.py --from 2026-06-10T03:30:00 --feed "ET Markets"

# Replay multiple feeds
python main.py --from 2026-06-10T03:30:00 --feed "ET Markets" --feed "ET Economy News"
```

Without `--from`, each feed starts from its saved `last_fetched` timestamp, capped at 6 hours back to avoid backlog.

---

## Batch sentiment scoring

Score saved articles that have not been evaluated yet:

```bash
# Score all unscored articles (uses FinBERT by default)
python scripts/score_articles.py

# Re-score everything
python scripts/score_articles.py --force

# Score only a specific date folder
python scripts/score_articles.py --dir data/articles/2026-06-10

# Use VADER instead of FinBERT (faster, no model download)
python scripts/score_articles.py --model vader
```

---

## Switching sentiment model

FinBERT is the default. Switch to VADER at runtime:

```bash
STOCKBROKER_SENTIMENT_MODEL=vader python main.py
STOCKBROKER_SENTIMENT_MODEL=vader streamlit run dashboard/app.py
```

FinBERT downloads ~440 MB on first use and is cached at `~/.cache/huggingface/`.

---

## Configuration

`config/feeds.yaml` holds only global runtime settings:

```yaml
global:
  output_dir: "data/articles"
  log_level: "INFO"                         # DEBUG | INFO | WARNING | ERROR
  log_file: "logs/rss_feed.log"             # omit to log to stdout only
  sentiment_window_hours: 6                 # how far back MSI looks
  sentiment_half_life_hours: 4              # time decay half-life
  sentiment_index_interval_minutes: 15      # how often MSI is recomputed
```

Override the config file path:

```bash
STOCKBROKER_CONFIG=/path/to/feeds.yaml python main.py
```

---

## Database management

```bash
# Stop database (data preserved in Docker volume)
docker compose -f config/docker-compose.yml down

# Stop and delete all data
docker compose -f config/docker-compose.yml down -v
```

---

## Output

**Articles** are saved to disk as plain-text files:

```
data/articles/
  2026-06-10/
    09-15-00_RBI_cuts_repo_rate_by_25bps.txt
    ...
```

Each file:
```
Title:  RBI cuts repo rate by 25bps
Author: Mint Staff
Date:   2026-06-10 09:15:00 UTC
URL:    https://...
------------------------------------------------------------------------

Full article text...
```

**Sentiment scores** and **MSI snapshots** are stored in PostgreSQL (`article_sentiment` and `sentiment_index` tables).

---

## Project structure

```
main.py                  — Feed fetcher + MSI scheduler
config.py                — GlobalConfig, FeedConfig dataclasses
dashboard/app.py         — Streamlit dashboard
rss_feed/                — Feed fetching, parsing, storage
db/                      — All database reads and writes
sentiment/               — Sentiment models (FinBERT, VADER), MSI aggregator
config/                  — feeds.yaml, database.yaml, docker-compose.yml
scripts/                 — One-time migration and batch-scoring scripts
data/articles/           — Saved article text files (auto-created)
logs/                    — Log files (auto-created)
```
