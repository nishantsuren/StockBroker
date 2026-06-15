import logging
from .base import SentimentModel, SentimentScore

logger = logging.getLogger(__name__)


class VaderModel(SentimentModel):
    """
    VADER (Valence Aware Dictionary and sEntiment Reasoner).
    Lightweight rule-based model; good for news headlines, no download required.
    """

    def __init__(self):
        self._analyzer = None

    @property
    def name(self) -> str:
        return 'vader'

    def _load(self):
        if self._analyzer is not None:
            return
        try:
            from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
        except ImportError:
            raise RuntimeError(
                "vaderSentiment is required for the VADER model. "
                "Run: pip install vaderSentiment"
            )
        self._analyzer = SentimentIntensityAnalyzer()

    def score(self, text: str) -> SentimentScore:
        self._load()
        scores = self._analyzer.polarity_scores(text)
        compound = round(scores['compound'], 4)  # already -1.0 to 1.0
        if compound >= 0.05:
            label = 'positive'
        elif compound <= -0.05:
            label = 'negative'
        else:
            label = 'neutral'
        confidence = round(abs(compound), 4)
        return SentimentScore(label=label, score=compound, confidence=confidence)
