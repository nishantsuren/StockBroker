import argparse
import logging
import os
import sys
from datetime import datetime, timezone
from typing import Optional

from rss_feed.config import load_config, FeedConfig
from rss_feed.fetcher import fetch_feed
from rss_feed.html_fetcher import fetch_html_listing
from rss_feed.parser import fetch_article_content, format_article
from rss_feed.scheduler import run_scheduler
from rss_feed.state import FetchState
from rss_feed.storage import save_article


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


def _make_job(feed_cfg: FeedConfig, state: FetchState, output_dir: str):
    log = logging.getLogger('rss_feed.job')
    _fetch = fetch_html_listing if feed_cfg.source_type == 'html' else fetch_feed

    def job():
        log.info("--- Fetching '%s' ---", feed_cfg.name)
        last_fetched = state.get_last_fetched(feed_cfg.url)
        articles, latest_dt = _fetch(feed_cfg.url, last_fetched)
        log.info("Found %d new article(s) in '%s'", len(articles), feed_cfg.name)

        for article in articles:
            # html_fetcher pre-fetches content; rss feeds scrape it here
            content = article.pop('_content', None)
            if content is None and feed_cfg.fetch_full_article and article.get('url'):
                content = fetch_article_content(article['url'])
            formatted = format_article(article, content)
            save_article(output_dir, article, formatted)

        if latest_dt:
            state.update_last_fetched(feed_cfg.url, latest_dt)
            log.info("Updated last-fetched for '%s' to %s", feed_cfg.name, latest_dt)

    return job


def main():
    args = _parse_args()

    config_path = os.environ.get('STOCKBROKER_CONFIG', 'config/feeds.yaml')
    config = load_config(config_path)

    _setup_logging(config.global_config.log_level, config.global_config.log_file)

    log = logging.getLogger('rss_feed')

    os.makedirs(config.global_config.output_dir, exist_ok=True)

    state = FetchState(config.global_config.state_file)

    # Parse --from datetime once; naive datetimes are assumed UTC
    replay_from: Optional[datetime] = None
    if args.replay_from:
        replay_from = datetime.fromisoformat(args.replay_from)
        if replay_from.tzinfo is None:
            replay_from = replay_from.replace(tzinfo=timezone.utc)

    jobs = []
    for feed_cfg in config.feeds:
        if not feed_cfg.enabled:
            log.info("Skipping disabled feed: '%s'", feed_cfg.name)
            continue

        # --from CLI flag: override state for replay
        if replay_from is not None:
            applies_to_feed = (
                not args.feed_names or feed_cfg.name in args.feed_names
            )
            if applies_to_feed:
                state.update_last_fetched(feed_cfg.url, replay_from)
                log.info(
                    "Replay override for '%s': starting from %s",
                    feed_cfg.name, replay_from.isoformat(),
                )

        # fetch_from in config: seed initial state only when no state exists yet
        elif feed_cfg.fetch_from and state.get_last_fetched(feed_cfg.url) is None:
            state.update_last_fetched(feed_cfg.url, feed_cfg.fetch_from)
            log.info(
                "Seeding initial fetch_from for '%s': %s",
                feed_cfg.name, feed_cfg.fetch_from.isoformat(),
            )

        job_fn = _make_job(feed_cfg, state, config.global_config.output_dir)
        job_fn()
        jobs.append((feed_cfg, job_fn))

    if jobs:
        run_scheduler(jobs)
    else:
        log.warning("No enabled feeds found — exiting.")


if __name__ == '__main__':
    main()
