import math
import logging
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta

from db.connection import get_connection

logger = logging.getLogger(__name__)

_BULLISH_THRESHOLD = 0.15
_BEARISH_THRESHOLD = -0.15

_QUERY = """
    SELECT raw_score, source_weight, published_at
    FROM article_sentiment
    WHERE published_at > %s
      AND published_at IS NOT NULL;
"""


@dataclass
class SentimentIndex:
    score: float
    label: str            # 'BULLISH' | 'NEUTRAL' | 'BEARISH'
    article_count: int
    window_hours: float
    half_life_hours: float
    computed_at: datetime


def _label(score: float) -> str:
    if score > _BULLISH_THRESHOLD:
        return 'BULLISH'
    if score < _BEARISH_THRESHOLD:
        return 'BEARISH'
    return 'NEUTRAL'


def compute_index(
    window_hours: float = 6.0,
    half_life_hours: float = 4.0,
) -> SentimentIndex:
    """
    Compute the Market Sentiment Index from article_sentiment rows published
    within the last `window_hours` hours.

    Each article's contribution is weighted by:
      - source_weight  (credibility tier of the feed)
      - time decay     exp(-0.693 * age_hours / half_life_hours)

    Returns a SentimentIndex with a score in [-1.0, +1.0].
    """
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=window_hours)

    conn = get_connection()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(_QUERY, (cutoff,))
            rows = cur.fetchall()
    finally:
        conn.close()

    if not rows:
        logger.info("No scored articles in the last %.1f hours — MSI defaulting to 0.0", window_hours)
        return SentimentIndex(
            score=0.0,
            label='NEUTRAL',
            article_count=0,
            window_hours=window_hours,
            half_life_hours=half_life_hours,
            computed_at=now,
        )

    weighted_sum = 0.0
    weight_total = 0.0

    for raw_score, source_weight, published_at in rows:
        if published_at.tzinfo is None:
            published_at = published_at.replace(tzinfo=timezone.utc)
        age_hours = (now - published_at).total_seconds() / 3600
        decay = math.exp(-0.693 * age_hours / half_life_hours)
        w = source_weight * decay
        weighted_sum += raw_score * w
        weight_total += w

    score = round(weighted_sum / weight_total, 4) if weight_total > 0 else 0.0

    return SentimentIndex(
        score=score,
        label=_label(score),
        article_count=len(rows),
        window_hours=window_hours,
        half_life_hours=half_life_hours,
        computed_at=now,
    )
