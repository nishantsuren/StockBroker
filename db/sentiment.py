import logging
from datetime import datetime, timezone, timedelta
from typing import Optional

from db.connection import get_connection
from sentiment.base import ArticleSentiment

logger = logging.getLogger(__name__)

_CREATE_TABLE = """
    CREATE TABLE IF NOT EXISTS article_sentiment (
        id              SERIAL PRIMARY KEY,
        article_url     TEXT        NOT NULL UNIQUE,
        feed_name       TEXT        NOT NULL,
        title           TEXT,
        published_at    TIMESTAMPTZ,
        sentiment_label TEXT        NOT NULL,
        raw_score       FLOAT       NOT NULL,
        confidence      FLOAT       NOT NULL,
        source_weight   FLOAT       NOT NULL,
        weighted_score  FLOAT       NOT NULL,
        model           TEXT        NOT NULL,
        scored_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    CREATE INDEX IF NOT EXISTS idx_article_sentiment_published
        ON article_sentiment (published_at);
    CREATE INDEX IF NOT EXISTS idx_article_sentiment_feed
        ON article_sentiment (feed_name);
"""

_UPSERT = """
    INSERT INTO article_sentiment
        (article_url, feed_name, title, published_at,
         sentiment_label, raw_score, confidence,
         source_weight, weighted_score, model)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    ON CONFLICT (article_url) DO UPDATE SET
        sentiment_label = EXCLUDED.sentiment_label,
        raw_score       = EXCLUDED.raw_score,
        confidence      = EXCLUDED.confidence,
        source_weight   = EXCLUDED.source_weight,
        weighted_score  = EXCLUDED.weighted_score,
        model           = EXCLUDED.model,
        scored_at       = NOW();
"""


def load_scored_urls() -> set[str]:
    """Return the set of article URLs that already have a sentiment score."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT article_url FROM article_sentiment;")
            return {row[0] for row in cur.fetchall()}
    finally:
        conn.close()


def create_schema() -> None:
    """Create article_sentiment table and indexes if they do not exist."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(_CREATE_TABLE)
        logger.info("article_sentiment table ready")
    finally:
        conn.close()


def save_score(
    article_url: str,
    feed_name: str,
    title: Optional[str],
    published_at: Optional[datetime],
    result: ArticleSentiment,
) -> None:
    """Upsert a sentiment result. Re-scoring the same URL updates the row."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(_UPSERT, (
                article_url, feed_name, title, published_at,
                result.label, result.score, result.confidence,
                result.source_weight, result.weighted_score, result.model,
            ))
        logger.debug(
            "Scored %s → %s %.4f (weighted: %.4f)",
            article_url, result.label, result.score, result.weighted_score,
        )
    finally:
        conn.close()


_INSERT_INDEX = """
    INSERT INTO sentiment_index
        (score, label, article_count, window_hours, half_life_hours)
    VALUES (%s, %s, %s, %s, %s);
"""


def load_latest_index() -> Optional[dict]:
    """Return the most recent sentiment_index row as a dict, or None if empty."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("""
                SELECT score, label, article_count, window_hours, half_life_hours, computed_at
                FROM sentiment_index
                ORDER BY computed_at DESC
                LIMIT 1;
            """)
            row = cur.fetchone()
        if row is None:
            return None
        keys = ('score', 'label', 'article_count', 'window_hours', 'half_life_hours', 'computed_at')
        return dict(zip(keys, row))
    finally:
        conn.close()


def load_index_history(hours: int = 24) -> list[dict]:
    """Return sentiment_index rows from the last `hours` hours, oldest first."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("""
                SELECT computed_at, score, label
                FROM sentiment_index
                WHERE computed_at > %s
                ORDER BY computed_at ASC;
            """, (cutoff,))
            keys = ('computed_at', 'score', 'label')
            return [dict(zip(keys, row)) for row in cur.fetchall()]
    finally:
        conn.close()


def load_recent_article_scores(limit: int = 50) -> list[dict]:
    """Return the `limit` most recent rows from article_sentiment."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("""
                SELECT published_at, feed_name, sentiment_label,
                       raw_score, confidence, weighted_score
                FROM article_sentiment
                ORDER BY published_at DESC
                LIMIT %s;
            """, (limit,))
            keys = ('published_at', 'feed_name', 'sentiment_label',
                    'raw_score', 'confidence', 'weighted_score')
            return [dict(zip(keys, row)) for row in cur.fetchall()]
    finally:
        conn.close()


def save_index(
    score: float,
    label: str,
    article_count: int,
    window_hours: float,
    half_life_hours: float,
) -> None:
    """Append a Market Sentiment Index snapshot to the sentiment_index table."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(_INSERT_INDEX, (score, label, article_count, window_hours, half_life_hours))
    finally:
        conn.close()


def get_sentiment_index_range(start: datetime, end: datetime) -> list:
    """Return all sentiment_index rows in [start, end), ordered by computed_at ASC."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("""
                SELECT computed_at, score, label, article_count, window_hours, half_life_hours
                FROM sentiment_index
                WHERE computed_at >= %s AND computed_at < %s
                ORDER BY computed_at ASC;
            """, (start, end))
            keys = ('computed_at', 'score', 'label', 'article_count', 'window_hours', 'half_life_hours')
            return [dict(zip(keys, row)) for row in cur.fetchall()]
    finally:
        conn.close()
