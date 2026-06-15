import argparse
import logging
import os
import sys
from datetime import datetime, timezone, timedelta
from typing import Optional

from functools import partial

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.interval import IntervalTrigger

from config import load_config, FeedConfig
from db.feeds import load_feeds
from db.sentiment import save_score
from sentiment import score_article
from sentiment.scheduler_job import compute_and_store_index
from rss_feed.fetcher import fetch_feed
from rss_feed.html_fetcher import fetch_html_listing
from rss_feed.parser import fetch_article_content, format_article
from rss_feed.state import FetchState
from rss_feed.storage import save_article

# Maps source_type → fetcher callable. Add new source types here.
_FETCHERS = {
    'rss': fetch_feed,
    'html': fetch_html_listing,
}


def _setup_logging(level: str, log_file: Optional[str]):
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    if log_file:
        os.makedirs(os.path.dirname(log_file) or '.', exist_ok=True)
        handlers.append(logging.FileHandler(log_file, encoding='utf-8'))
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
        handlers=handlers,
    )


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description='StockBroker RSS feed aggregator')
    parser.add_argument(
        '--from', dest='replay_from', metavar='DATETIME',
        help=(
            'Replay fetch starting from this ISO 8601 datetime '
            '(e.g. 2024-01-01T00:00:00 or 2024-01-01T00:00:00+00:00). '
            'Overrides saved state. Naive datetimes are treated as UTC.'
        ),
    )
    parser.add_argument(
        '--feed', dest='feed_names', action='append', metavar='NAME',
        help=(
            'Limit --from override to this feed name. '
            'Can be repeated for multiple feeds. '
            'Omit to apply --from to all feeds.'
        ),
    )
    return parser.parse_args()


def _make_job(feed_cfg: FeedConfig, state: FetchState, output_dir: str, fetcher):
    log = logging.getLogger('rss_feed.job')

    def job():
        log.info("--- Fetching '%s' ---", feed_cfg.name)
        last_fetched = state.get_last_fetched(feed_cfg.url)
        articles, latest_dt = fetcher(feed_cfg.url, last_fetched)
        log.info("Found %d new article(s) in '%s'", len(articles), feed_cfg.name)

        for article in articles:
            article_url = article.get('url', '')
            if article_url and state.is_seen(article_url):
                log.debug("Skipping already-seen article: %s", article_url)
                continue

            # html_fetcher pre-fetches content; rss feeds scrape it here
            content = article.pop('_content', None)
            if content is None and feed_cfg.fetch_full_article and article_url:
                content = fetch_article_content(article_url)
            formatted = format_article(article, content)
            save_article(output_dir, article, formatted)

            if article_url:
                pub_dt = article.get('published') or datetime.now(timezone.utc)
                state.mark_seen(article_url, pub_dt)
                try:
                    sentiment = score_article(article.get('title', ''), content, feed_cfg.name)
                    save_score(article_url, feed_cfg.name, article.get('title'), pub_dt, sentiment)
                except Exception as exc:
                    log.warning("Sentiment scoring failed for %s: %s", article_url, exc)

        if latest_dt:
            state.update_last_fetched(feed_cfg.url, latest_dt)
            log.info("Updated last-fetched for '%s' to %s", feed_cfg.name, latest_dt)

    return job


def main():
    args = _parse_args()

    config_path = os.environ.get('STOCKBROKER_CONFIG', 'config/feeds.yaml')
    config = load_config(config_path)

    _setup_logging(config.log_level, config.log_file)

    log = logging.getLogger('rss_feed')

    os.makedirs(config.output_dir, exist_ok=True)

    state = FetchState()

    feeds = load_feeds()
    if not feeds:
        log.warning("No feeds found in database — exiting.")
        return

    # Parse --from datetime once; naive datetimes are assumed UTC
    replay_from: Optional[datetime] = None
    if args.replay_from:
        replay_from = datetime.fromisoformat(args.replay_from)
        if replay_from.tzinfo is None:
            replay_from = replay_from.replace(tzinfo=timezone.utc)

    _max_lookback = datetime.now(timezone.utc) - timedelta(hours=6)

    jobs = []
    for feed_cfg in feeds:
        if not feed_cfg.enabled:
            log.info("Skipping disabled feed: '%s'", feed_cfg.name)
            continue

        if replay_from is not None:
            # Explicit --from: apply to selected feeds (or all if no --feed given)
            applies_to_feed = (
                not args.feed_names or feed_cfg.name in args.feed_names
            )
            if applies_to_feed:
                state.update_last_fetched(feed_cfg.url, replay_from)
                log.info(
                    "Replay override for '%s': starting from %s",
                    feed_cfg.name, replay_from.isoformat(),
                )
        else:
            # No --from: use saved state, but cap stale or missing state at 6 hours back
            last = state.get_last_fetched(feed_cfg.url)
            if last is None or last < _max_lookback:
                state.update_last_fetched(feed_cfg.url, _max_lookback)
                log.info(
                    "Capping look-back for '%s' to %s (was %s)",
                    feed_cfg.name, _max_lookback.isoformat(),
                    last.isoformat() if last else 'none',
                )

        fetcher = _FETCHERS.get(feed_cfg.source_type)
        if fetcher is None:
            log.error("Unknown source_type '%s' for feed '%s' — skipping", feed_cfg.source_type, feed_cfg.name)
            continue

        job_fn = _make_job(feed_cfg, state, config.output_dir, fetcher)
        job_fn()
        jobs.append((feed_cfg, job_fn))

    if not jobs:
        log.warning("No enabled feeds found — exiting.")
        return

    msi_job = partial(
        compute_and_store_index,
        window_hours=config.sentiment_window_hours,
        half_life_hours=config.sentiment_half_life_hours,
    )
    msi_job()  # run immediately on startup

    scheduler = BlockingScheduler(timezone='UTC')

    for feed_cfg, job_fn in jobs:
        scheduler.add_job(
            job_fn,
            trigger=IntervalTrigger(minutes=feed_cfg.frequency_minutes),
            id=feed_cfg.url,
            name=feed_cfg.name,
            replace_existing=True,
            max_instances=1,
        )
        log.info("Scheduled '%s' every %d minutes", feed_cfg.name, feed_cfg.frequency_minutes)

    scheduler.add_job(
        msi_job,
        trigger=IntervalTrigger(minutes=config.sentiment_index_interval_minutes),
        id='sentiment_msi',
        name='Market Sentiment Index',
        replace_existing=True,
        max_instances=1,
    )
    log.info("Scheduled MSI every %d minutes", config.sentiment_index_interval_minutes)

    log.info("Scheduler running. Press Ctrl+C to stop.")
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        log.info("Scheduler stopped.")


if __name__ == '__main__':
    main()
