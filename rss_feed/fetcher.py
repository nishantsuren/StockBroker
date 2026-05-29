import feedparser
import logging
from calendar import timegm
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import List, Optional, Tuple

logger = logging.getLogger(__name__)


def _parse_entry_date(entry) -> Optional[datetime]:
    """Return a UTC-aware datetime from a feedparser entry, or None."""
    for attr in ('published_parsed', 'updated_parsed'):
        t = getattr(entry, attr, None)
        if t:
            try:
                return datetime.fromtimestamp(timegm(t), tz=timezone.utc)
            except Exception:
                pass

    for attr in ('published', 'updated'):
        s = getattr(entry, attr, None)
        if s:
            try:
                return parsedate_to_datetime(s).astimezone(timezone.utc)
            except Exception:
                pass

    return None


def fetch_feed(
    url: str,
    last_fetched: Optional[datetime],
) -> Tuple[List[dict], Optional[datetime]]:
    """
    Parse an RSS/Atom feed at `url`, following pagination 'next' links.

    Returns only entries published after `last_fetched` (or all entries when
    `last_fetched` is None), and the datetime of the newest article found.
    """
    articles: List[dict] = []
    latest_dt: Optional[datetime] = None
    current_url: Optional[str] = url

    while current_url:
        logger.info("Fetching feed page: %s", current_url)
        try:
            feed = feedparser.parse(current_url)
        except Exception as exc:
            logger.error("Failed to parse feed %s: %s", current_url, exc)
            break

        if feed.bozo and not feed.entries:
            logger.error(
                "Feed error at %s: %s", current_url, feed.bozo_exception
            )
            break

        reached_old = False
        for entry in feed.entries:
            pub_dt = _parse_entry_date(entry)

            if pub_dt and last_fetched and pub_dt <= last_fetched:
                reached_old = True
                continue

            if pub_dt and (latest_dt is None or pub_dt > latest_dt):
                latest_dt = pub_dt

            articles.append({
                'title': entry.get('title', 'No Title').strip(),
                'url': entry.get('link', ''),
                'author': entry.get('author', '').strip(),
                'published': pub_dt,
                'summary': entry.get('summary', ''),
            })

        # Follow RFC 5005 pagination only while we haven't hit old content
        next_url = None
        if not reached_old:
            for link in feed.feed.get('links', []):
                if link.get('rel') == 'next':
                    next_url = link.get('href')
                    break

        current_url = next_url

    return articles, latest_dt
