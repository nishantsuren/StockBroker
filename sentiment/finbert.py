import logging
from .base import SentimentModel, SentimentScore

logger = logging.getLogger(__name__)

_MODEL_NAME = 'ProsusAI/finbert'
_MAX_CHARS = 512  # safe input length before tokenisation


class FinBERTModel(SentimentModel):
    """
    FinBERT (ProsusAI/finbert) — BERT fine-tuned on financial news.
    The pipeline is loaded lazily on first call and cached for the process lifetime.
    """

    def __init__(self):
        self._pipeline = None

    @property
    def name(self) -> str:
        return 'finbert'

    def _load(self):
        if self._pipeline is not None:
            return
        try:
            from transformers import pipeline
        except ImportError:
            raise RuntimeError(
                "transformers is required for FinBERT. "
                "Run: pip install transformers torch"
            )
        logger.info("Loading FinBERT model '%s' (first-time download may take a moment)…", _MODEL_NAME)
        self._pipeline = pipeline(
            'sentiment-analysis',
            model=_MODEL_NAME,
            tokenizer=_MODEL_NAME,
            truncation=True,
            max_length=512,
        )
        logger.info("FinBERT model loaded.")

    def score(self, text: str) -> SentimentScore:
        self._load()
        result = self._pipeline(text[:_MAX_CHARS])[0]
        label = result['label'].lower()   # 'positive' | 'negative' | 'neutral'
        confidence = round(result['score'], 4)
        # Map to signed score: positive → +confidence, negative → -confidence
        if label == 'positive':
            score = confidence
        elif label == 'negative':
            score = -confidence
        else:
            score = 0.0
        return SentimentScore(label=label, score=round(score, 4), confidence=confidence)
