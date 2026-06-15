#!/usr/bin/env python3
"""
One-time migration: reads state/fetch_state.json and writes both
last_fetched and seen_urls into the database.
Safe to re-run — uses upsert / ON CONFLICT DO NOTHING.

Usage (from repo root, venv active, Postgres container running):
    python scripts/seed_state.py
"""
import json
import sys
import os
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db.state import create_schema, seed_from_state

STATE_FILE = 'state/fetch_state.json'

with open(STATE_FILE) as f:
    raw = json.load(f)

# Handle both old flat format {"feed_url": "datetime"} and current structured format
if 'last_fetched' in raw:
    last_fetched_raw = raw['last_fetched']
    seen_urls_raw = raw.get('seen_urls', {})
else:
    last_fetched_raw = raw
    seen_urls_raw = {}

last_fetched = {url: datetime.fromisoformat(s) for url, s in last_fetched_raw.items()}
seen_urls    = {url: datetime.fromisoformat(s) for url, s in seen_urls_raw.items()}

create_schema()
seed_from_state(last_fetched, seen_urls)
print(f"Migrated {len(last_fetched)} last_fetched and {len(seen_urls)} seen_urls to the database.")
