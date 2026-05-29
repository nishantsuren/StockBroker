import logging
from typing import Callable, List, Tuple

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.interval import IntervalTrigger

from rss_feed.config import FeedConfig

logger = logging.getLogger(__name__)


def run_scheduler(jobs: List[Tuple[FeedConfig, Callable]]):
    """
    Start a blocking scheduler that runs each job_fn on its configured interval.

    `jobs` is a list of (FeedConfig, zero-arg callable) tuples. Each callable
    fetches one feed and is invoked immediately at startup, then on the
    configured interval.
    """
    scheduler = BlockingScheduler(timezone='UTC')

    for feed_cfg, job_fn in jobs:
        scheduler.add_job(
            job_fn,
            trigger=IntervalTrigger(minutes=feed_cfg.frequency_minutes),
            id=feed_cfg.name,
            name=feed_cfg.name,
            replace_existing=True,
            max_instances=1,    # skip if previous run is still active
        )
        logger.info(
            "Scheduled '%s' every %d minutes",
            feed_cfg.name,
            feed_cfg.frequency_minutes,
        )

    logger.info("Scheduler running. Press Ctrl+C to stop.")
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler stopped.")
