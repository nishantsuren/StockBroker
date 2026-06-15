import logging
from db.connection import get_connection

logger = logging.getLogger(__name__)

_SQL = """
    CREATE TABLE IF NOT EXISTS sentiment_index (
        id              SERIAL PRIMARY KEY,
        computed_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        score           FLOAT       NOT NULL,
        label           TEXT        NOT NULL,
        article_count   INTEGER     NOT NULL,
        window_hours    FLOAT       NOT NULL,
        half_life_hours FLOAT       NOT NULL
    );
    CREATE INDEX IF NOT EXISTS idx_sentiment_index_computed_at
        ON sentiment_index (computed_at);
"""


def create_schema() -> None:
    """Create the sentiment_index table and index if they do not already exist."""
    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(_SQL)
        logger.info("sentiment_index table ready")
    finally:
        conn.close()
