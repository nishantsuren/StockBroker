"""
Source credibility weights for sentiment scoring.
The weight reflects how reliable/high-signal the source is for market sentiment.
Ordered from most specific to least specific for prefix-match lookup.
"""

_WEIGHTS: list[tuple[str, float]] = [
    # Weight 1.0 — authoritative: primary price movers
    ('reuters',                    1.0),
    ('ft ',                        1.0),
    ('ft global',                  1.0),
    ('federal reserve',            1.0),
    ('rbi',                        1.0),
    ('sebi',                       1.0),
    ('imf',                        1.0),
    # Weight 0.9 — high-quality Indian financial press
    ('business standard economy',  0.9),
    ('business standard',          0.9),
    ('et economy',                 0.9),
    # Weight 0.8 — solid international / specialist
    ('cnbc',                       0.8),
    # Weight 0.75 — mainstream Indian financial news
    ('moneycontrol',               0.75),
    ('mc ',                        0.75),
    ('marketwatch',                0.75),
    # Weight 0.7 — general ET coverage
    ('et ',                        0.7),
]

_DEFAULT_WEIGHT = 0.7


def get_source_weight(feed_name: str) -> float:
    """
    Return the credibility weight for a feed name.
    Matches on lowercased prefix; falls back to _DEFAULT_WEIGHT.
    """
    lower = feed_name.lower()
    for prefix, weight in _WEIGHTS:
        if lower.startswith(prefix):
            return weight
    return _DEFAULT_WEIGHT
