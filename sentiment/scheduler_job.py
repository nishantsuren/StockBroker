import logging

from sentiment.aggregator import compute_index
from db.sentiment import save_index

logger = logging.getLogger(__name__)


def compute_and_store_index(
    window_hours: float = 6.0,
    half_life_hours: float = 4.0,
) -> None:
    """
    Compute the current Market Sentiment Index and persist it.
    Designed to be called as a zero-arg APScheduler job (via functools.partial).
    """
    result = compute_index(window_hours, half_life_hours)
    save_index(
        score=result.score,
        label=result.label,
        article_count=result.article_count,
        window_hours=result.window_hours,
        half_life_hours=result.half_life_hours,
    )
    logger.info(
        "MSI computed: %.3f (%s) from %d articles",
        result.score, result.label, result.article_count,
    )
