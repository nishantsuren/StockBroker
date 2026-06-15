from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class SentimentScore:
    """Raw output from a sentiment model."""
    label: str       # 'positive' | 'negative' | 'neutral'
    score: float     # -1.0 (bearish) to +1.0 (bullish)
    confidence: float  # 0.0 to 1.0 — model's certainty in the prediction


@dataclass
class ArticleSentiment:
    """Sentiment score after applying source credibility weighting."""
    label: str
    score: float          # raw model score
    confidence: float
    source_weight: float  # from source weight registry
    weighted_score: float  # score * source_weight
    model: str            # which model produced this score


class SentimentModel(ABC):
    """
    Interface every sentiment model must implement.
    score() receives the text to analyse and returns a SentimentScore.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Short identifier used in DB records and logs."""
        ...

    @abstractmethod
    def score(self, text: str) -> SentimentScore:
        """Return a SentimentScore for the given text."""
        ...
