#!/usr/bin/env python3
"""
Creates the sentiment_index table and index if they do not already exist.
Run once before starting the application for the first time.

Usage (from repo root, venv active, Postgres container running):
    python scripts/seed_sentiment_index.py
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db.create_sentiment_index import create_schema

create_schema()
print("sentiment_index table ready.")
