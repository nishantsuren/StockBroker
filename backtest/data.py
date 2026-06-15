import logging
import os
from datetime import date, timedelta
from typing import Optional

import pandas as pd

logger = logging.getLogger(__name__)

_CACHE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    'data', 'nifty_cache.csv',
)


def _load_cache() -> Optional[pd.DataFrame]:
    if not os.path.exists(_CACHE_PATH):
        return None
    df = pd.read_csv(_CACHE_PATH, parse_dates=['date'])
    df['date'] = df['date'].dt.date
    return df


def get_nifty_prices(start_date: date, end_date: date) -> pd.DataFrame:
    """
    Return daily OHLCV for Nifty 50 (^NSEI) as a DataFrame with columns:
    date, open, high, low, close, volume.

    Caches to data/nifty_cache.csv; re-fetches only when the requested
    range extends beyond what is cached.
    """
    cached = _load_cache()
    if cached is not None:
        if cached['date'].min() <= start_date and cached['date'].max() >= end_date:
            mask = (cached['date'] >= start_date) & (cached['date'] <= end_date)
            return cached[mask].reset_index(drop=True)

    logger.info("Fetching Nifty 50 prices from yfinance: %s → %s", start_date, end_date)
    import yfinance as yf  # deferred import — not needed for non-backtest runs

    # end is exclusive in yfinance, so add a small buffer to ensure end_date is included
    fetch_end = end_date + timedelta(days=1)
    raw = yf.Ticker("^NSEI").history(
        start=start_date.isoformat(),
        end=fetch_end.isoformat(),
        auto_adjust=True,
    )

    if raw.empty:
        logger.warning("yfinance returned no data for ^NSEI in %s – %s", start_date, end_date)
        return pd.DataFrame(columns=['date', 'open', 'high', 'low', 'close', 'volume'])

    # yfinance may return timezone-aware DatetimeIndex; normalize to plain date
    df = pd.DataFrame({
        'date': raw.index.date,
        'open': raw['Open'].values,
        'high': raw['High'].values,
        'low': raw['Low'].values,
        'close': raw['Close'].values,
        'volume': raw['Volume'].values,
    })

    # Merge with existing cache so we don't lose previously fetched data
    if cached is not None:
        df = pd.concat([cached, df]).drop_duplicates(subset=['date']).sort_values('date')

    os.makedirs(os.path.dirname(_CACHE_PATH), exist_ok=True)
    df.to_csv(_CACHE_PATH, index=False)

    mask = (df['date'] >= start_date) & (df['date'] <= end_date)
    return df[mask].reset_index(drop=True)
