import logging
from datetime import datetime, timezone
from typing import Optional

import db.state as db_state

logger = logging.getLogger(__name__)


class FetchState:
    """
    Tracks last-fetched timestamps per feed URL and seen article URLs.
    All state is persisted in the database (feed_state and seen_articles tables).
    In-memory dicts are loaded at startup and kept in sync on every write.
    """

    def __init__(self):
        db_state.create_schema()
        self._last_fetched: dict[str, datetime] = db_state.load_last_fetched()
        self._seen_urls: dict[str, datetime] = db_state.load_seen_urls()
        logger.info(
            "FetchState loaded: %d feed(s), %d seen article(s)",
            len(self._last_fetched), len(self._seen_urls),
        )

    def get_last_fetched(self, feed_url: str) -> Optional[datetime]:
        return self._last_fetched.get(feed_url)

    def update_last_fetched(self, feed_url: str, dt: datetime) -> None:
        self._last_fetched[feed_url] = dt
        db_state.upsert_last_fetched(feed_url, dt)

    def is_seen(self, article_url: str) -> bool:
        return article_url in self._seen_urls

    def mark_seen(self, article_url: str, pub_dt: datetime) -> None:
        self._seen_urls[article_url] = pub_dt
        db_state.upsert_seen_article(article_url, pub_dt)
