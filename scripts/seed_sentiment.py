#!/usr/bin/env python3
"""
Creates the article_sentiment table and indexes if they do not exist.
Run once before starting the application for the first time.

Usage (from repo root, venv active, Postgres container running):
    python scripts/seed_sentiment.py
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db.sentiment import create_schema

create_schema()
print("article_sentiment table ready.")
