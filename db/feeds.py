import logging
from datetime import timezone
from typing import List

from config import FeedConfig
from db.connection import get_connection

logger = logging.getLogger(__name__)

_CREATE_TABLE = """
    CREATE TABLE IF NOT EXISTS feeds (
        id               SERIAL PRIMARY KEY,
        name             TEXT        NOT NULL,
        url              TEXT        NOT NULL UNIQUE,
        source_type      TEXT        NOT NULL DEFAULT 'rss',
        frequency_minutes INTEGER    NOT NULL,
        fetch_full_article BOOLEAN   NOT NULL DEFAULT TRUE,
        enabled          BOOLEAN     NOT NULL DEFAULT TRUE,
        fetch_from       TIMESTAMPTZ
    );
"""

_SELECT_ALL = """
    SELECT name, url, source_type, frequency_minutes,
           fetch_full_article, enabled, fetch_from
    FROM feeds
    ORDER BY id;
"""

_UPSERT = """
    INSERT INTO feeds
        (name, url, source_type, frequency_minutes, fetch_full_article, enabled, fetch_from)
    VALUES (%s, %s, %s, %s, %s, %s, %s)
    ON CONFLICT (url) DO UPDATE SET
        name               = EXCLUDED.name,
        source_type        = EXCLUDED.source_type,
        frequency_minutes  = EXCLUDED.frequency_minutes,
        fetch_full_article = EXCLUDED.fetch_full_article,
        enabled            = EXCLUDED.enabled,
        fetch_from         = EXCLUDED.fetch_from;
"""

_DELETE_BY_URL = "DELETE FROM feeds WHERE url = %s;"

_SET_ENABLED = "UPDATE feeds SET enabled = %s WHERE url = %s;"


def create_schema() -> None:
    """Create the feeds table if it does not already exist."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(_CREATE_TABLE)
        logger.info("feeds table ready")
    finally:
        conn.close()


def load_feeds() -> List[FeedConfig]:
    """Return every row in the feeds table as a list of FeedConfig objects."""
    conn = get_connection()
    feeds: List[FeedConfig] = []
    try:
        with conn, conn.cursor() as cur:
            cur.execute(_SELECT_ALL)
            for name, url, source_type, freq, full, enabled, fetch_from in cur.fetchall():
                if fetch_from is not None and fetch_from.tzinfo is None:
                    fetch_from = fetch_from.replace(tzinfo=timezone.utc)
                feeds.append(FeedConfig(
                    name=name,
                    url=url,
                    source_type=source_type,
                    frequency_minutes=freq,
                    fetch_full_article=full,
                    enabled=enabled,
                    fetch_from=fetch_from,
                ))
    finally:
        conn.close()
    logger.info("Loaded %d feed(s) from database", len(feeds))
    return feeds


def upsert_feed(feed: FeedConfig) -> None:
    """Insert a feed row, or update every column except url on conflict."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(_UPSERT, (
                feed.name, feed.url, feed.source_type, feed.frequency_minutes,
                feed.fetch_full_article, feed.enabled, feed.fetch_from,
            ))
        logger.debug("Upserted feed: %s", feed.url)
    finally:
        conn.close()


def delete_feed(url: str) -> None:
    """Remove a feed row by its URL."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(_DELETE_BY_URL, (url,))
        logger.info("Deleted feed: %s", url)
    finally:
        conn.close()


def set_enabled(url: str, enabled: bool) -> None:
    """Enable or disable a feed without touching any other column."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(_SET_ENABLED, (enabled, url))
        logger.info("Set enabled=%s for feed: %s", enabled, url)
    finally:
        conn.close()


def seed_from_configs(feeds: List[FeedConfig]) -> int:
    """Upsert a list of FeedConfig objects. Returns the count written."""
    for feed in feeds:
        upsert_feed(feed)
    logger.info("Seeded %d feed(s) into database", len(feeds))
    return len(feeds)
