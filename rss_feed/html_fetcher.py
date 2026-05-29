import logging
import time
import requests
from bs4 import BeautifulSoup
from datetime import datetime
from typing import List, Optional, Tuple
from urllib.parse import urlparse

import rss_feed.parsers  # triggers parser registration
from rss_feed.parsers.registry import get_parser

logger = logging.getLogger(__name__)


def _session() -> requests.Session:
    s = requests.Session()
    s.headers['User-Agent'] = (
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) '
        'AppleWebKit/537.36 (KHTML, like Gecko) '
        'Chrome/120.0.0.0 Safari/537.36'
    )
    return s


def fetch_html_listing(
    url: str,
    last_fetched: Optional[datetime],
) -> Tuple[List[dict], Optional[datetime]]:
    """
    Scrape an HTML news listing page and return new articles.

    Looks up the registered SiteParser for `url`'s domain to handle all
    site-specific extraction. Fetches each article page individually to
    obtain the published date and body text.
    Only articles published after `last_fetched` are returned.
    """
    domain = urlparse(url).netloc

    parser = get_parser(url)
    if parser is None:
        logger.error(
            "[%s] No HTML parser registered. "
            "Add one in rss_feed/parsers/ and register it in rss_feed/parsers/__init__.py.",
            domain,
        )
        return [], None

    session = _session()

    logger.info("[%s] Starting listing fetch: %s", domain, url)
    listing_start = time.monotonic()

    try:
        resp = session.get(url, timeout=15)
        resp.raise_for_status()
    except Exception as exc:
        logger.error("[%s] Failed to fetch listing page: %s", domain, exc)
        return [], None

    listing_soup = BeautifulSoup(resp.text, 'lxml')
    article_urls = parser.extract_listing(listing_soup)
    logger.info("[%s] Found %d article links (%.1fs)", domain, len(article_urls), time.monotonic() - listing_start)

    articles: List[dict] = []
    latest_dt: Optional[datetime] = None

    for idx, article_url in enumerate(article_urls, start=1):
        article_parser = get_parser(article_url) or parser
        article_domain = urlparse(article_url).netloc

        logger.info("[%s] [%d/%d] Fetching article: %s", article_domain, idx, len(article_urls), article_url)
        article_start = time.monotonic()

        try:
            resp = session.get(article_url, timeout=15)
            resp.raise_for_status()
        except Exception as exc:
            logger.warning("[%s] [%d/%d] Failed to fetch article: %s", article_domain, idx, len(article_urls), exc)
            continue

        article_soup = BeautifulSoup(resp.text, 'lxml')
        data = article_parser.extract_article(article_soup, article_url)
        if not data:
            logger.warning("[%s] [%d/%d] Parser returned no data for: %s", article_domain, idx, len(article_urls), article_url)
            continue

        pub_dt = data.get('published')
        if pub_dt and last_fetched and pub_dt <= last_fetched:
            logger.info("[%s] [%d/%d] Skipping already-seen: %s", article_domain, idx, len(article_urls), data.get('title', ''))
            continue

        if pub_dt and (latest_dt is None or pub_dt > latest_dt):
            latest_dt = pub_dt

        elapsed = time.monotonic() - article_start
        logger.info(
            "[%s] [%d/%d] Extracted '%s' by %s (published: %s) in %.1fs",
            article_domain, idx, len(article_urls),
            data.get('title', '')[:60],
            data.get('author') or 'Unknown',
            pub_dt.strftime('%Y-%m-%d %H:%M UTC') if pub_dt else 'Unknown',
            elapsed,
        )

        articles.append(data)

    total_elapsed = time.monotonic() - listing_start
    logger.info(
        "[%s] Completed: %d new article(s) extracted, %d skipped, total %.1fs",
        domain, len(articles), len(article_urls) - len(articles), total_elapsed,
    )

    return articles, latest_dt
