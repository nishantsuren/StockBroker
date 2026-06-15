import logging
from datetime import datetime, timezone, timedelta

from db.connection import get_connection

logger = logging.getLogger(__name__)

_SEEN_URLS_TTL_DAYS = 7

_CREATE_TABLES = """
    CREATE TABLE IF NOT EXISTS feed_state (
        feed_url     TEXT PRIMARY KEY,
        last_fetched TIMESTAMPTZ NOT NULL
    );

    CREATE TABLE IF NOT EXISTS seen_articles (
        article_url  TEXT PRIMARY KEY,
        published_at TIMESTAMPTZ NOT NULL
    );
"""

_LOAD_LAST_FETCHED = "SELECT feed_url, last_fetched FROM feed_state;"

_UPSERT_LAST_FETCHED = """
    INSERT INTO feed_state (feed_url, last_fetched)
    VALUES (%s, %s)
    ON CONFLICT (feed_url) DO UPDATE SET last_fetched = EXCLUDED.last_fetched;
"""

_LOAD_SEEN_URLS = """
    SELECT article_url, published_at FROM seen_articles
    WHERE published_at > %s;
"""

_UPSERT_SEEN_ARTICLE = """
    INSERT INTO seen_articles (article_url, published_at)
    VALUES (%s, %s)
    ON CONFLICT (article_url) DO NOTHING;
"""


def create_schema() -> None:
    """Create feed_state and seen_articles tables if they do not exist."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(_CREATE_TABLES)
        logger.info("State tables ready (feed_state, seen_articles)")
    finally:
        conn.close()


def load_last_fetched() -> dict[str, datetime]:
    """Return all last-fetched timestamps keyed by feed URL."""
    conn = get_connection()
    result: dict[str, datetime] = {}
    try:
        with conn, conn.cursor() as cur:
            cur.execute(_LOAD_LAST_FETCHED)
            for feed_url, last_fetched in cur.fetchall():
                if last_fetched.tzinfo is None:
                    last_fetched = last_fetched.replace(tzinfo=timezone.utc)
                result[feed_url] = last_fetched
    finally:
        conn.close()
    return result


def upsert_last_fetched(feed_url: str, dt: datetime) -> None:
    """Insert or update the last-fetched timestamp for a feed."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(_UPSERT_LAST_FETCHED, (feed_url, dt))
    finally:
        conn.close()


def load_seen_urls() -> dict[str, datetime]:
    """Return seen article URLs published within the last TTL days."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=_SEEN_URLS_TTL_DAYS)
    conn = get_connection()
    result: dict[str, datetime] = {}
    try:
        with conn, conn.cursor() as cur:
            cur.execute(_LOAD_SEEN_URLS, (cutoff,))
            for article_url, published_at in cur.fetchall():
                if published_at.tzinfo is None:
                    published_at = published_at.replace(tzinfo=timezone.utc)
                result[article_url] = published_at
    finally:
        conn.close()
    return result


def upsert_seen_article(article_url: str, pub_dt: datetime) -> None:
    """Record an article URL as seen. No-op if already present."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(_UPSERT_SEEN_ARTICLE, (article_url, pub_dt))
    finally:
        conn.close()


def seed_from_state(
    last_fetched: dict[str, datetime],
    seen_urls: dict[str, datetime],
) -> None:
    """Bulk-insert last_fetched and seen_urls data (idempotent via ON CONFLICT)."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            for feed_url, dt in last_fetched.items():
                cur.execute(_UPSERT_LAST_FETCHED, (feed_url, dt))
            for article_url, pub_dt in seen_urls.items():
                cur.execute(_UPSERT_SEEN_ARTICLE, (article_url, pub_dt))
        logger.info(
            "Seeded %d last_fetched and %d seen_urls into database",
            len(last_fetched), len(seen_urls),
        )
    finally:
        conn.close()
