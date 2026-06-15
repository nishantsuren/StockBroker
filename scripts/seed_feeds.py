#!/usr/bin/env python3
"""
Reads feed definitions from a YAML file with a feeds: block and upserts them
into the database. Safe to re-run — uses upsert on URL.

Usage (from repo root, venv active, Postgres container running):
    python scripts/seed_feeds.py --config path/to/feeds_with_entries.yaml
"""
import sys
import os
import yaml
import argparse
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import FeedConfig
from db.feeds import create_schema, seed_from_configs


def _parse_feeds(config_path: str):
    with open(config_path) as f:
        raw = yaml.safe_load(f)
    feeds = []
    for fc in raw.get('feeds', []):
        fetch_from = None
        if fc.get('fetch_from'):
            fetch_from = datetime.fromisoformat(str(fc['fetch_from']))
            if fetch_from.tzinfo is None:
                fetch_from = fetch_from.replace(tzinfo=timezone.utc)
        feeds.append(FeedConfig(
            name=fc['name'],
            url=fc['url'],
            frequency_minutes=fc['frequency_minutes'],
            fetch_full_article=fc.get('fetch_full_article', True),
            enabled=fc.get('enabled', True),
            fetch_from=fetch_from,
            source_type=fc.get('source_type', 'rss'),
        ))
    return feeds


parser = argparse.ArgumentParser()
parser.add_argument('--config', required=True, help='Path to YAML file with a feeds: block')
args = parser.parse_args()

feeds = _parse_feeds(args.config)
if not feeds:
    print(f"No feeds: entries found in {args.config}.")
    sys.exit(0)

create_schema()
count = seed_from_configs(feeds)
print(f"Seeded {count} feed(s) into the database.")
