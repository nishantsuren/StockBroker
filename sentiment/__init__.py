"""
Sentiment scoring for financial news articles.

Usage:
    from sentiment import score_article

    result = score_article(
        title="RBI cuts repo rate by 25bps",
        content="...",
        feed_name="ET Economy News",
    )
    # result.label, result.score, result.weighted_score, result.model

Model selection (default: finbert):
    Set STOCKBROKER_SENTIMENT_MODEL=vader to switch at runtime.
    Register additional models in _REGISTRY below.
"""

import os
import logging
from datetime import datetime, timezone
from typing import Optional

from .base import SentimentModel, ArticleSentiment
from .finbert import FinBERTModel
from .vader import VaderModel
from .weights import get_source_weight

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Model registry — add new models here; no other file needs to change.
# ---------------------------------------------------------------------------
_REGISTRY: dict[str, type[SentimentModel]] = {
    'finbert': FinBERTModel,
    'vader':   VaderModel,
}

_DEFAULT_MODEL = 'finbert'

# Module-level cache: one instance per model name, shared across all calls.
_instances: dict[str, SentimentModel] = {}


def get_model(name: Optional[str] = None) -> SentimentModel:
    """
    Return a cached SentimentModel instance.
    `name` defaults to STOCKBROKER_SENTIMENT_MODEL env var, then 'finbert'.
    """
    resolved = name or os.environ.get('STOCKBROKER_SENTIMENT_MODEL', _DEFAULT_MODEL)
    if resolved not in _REGISTRY:
        raise ValueError(
            f"Unknown sentiment model '{resolved}'. "
            f"Available: {sorted(_REGISTRY)}"
        )
    if resolved not in _instances:
        _instances[resolved] = _REGISTRY[resolved]()
    return _instances[resolved]


def score_article(
    title: str,
    content: Optional[str],
    feed_name: str,
    model_name: Optional[str] = None,
) -> ArticleSentiment:
    """
    Score one article. Title is repeated for emphasis; up to 400 chars of
    content are appended when available.

    Returns an ArticleSentiment with raw score, source weight, and
    the final weighted_score used for aggregation.
    """
    # Give title double weight by repeating it
    text = f"{title}. {title}. {(content or '')[:400]}".strip()

    model = get_model(model_name)
    raw = model.score(text)
    weight = get_source_weight(feed_name)
    weighted = round(raw.score * weight, 4)

    return ArticleSentiment(
        label=raw.label,
        score=raw.score,
        confidence=raw.confidence,
        source_weight=weight,
        weighted_score=weighted,
        model=model.name,
    )
