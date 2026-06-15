import logging
from dataclasses import dataclass, field
from datetime import date, datetime, timezone, timedelta
from typing import Optional

import pandas as pd
from scipy import stats

from backtest.data import get_nifty_prices
from db.sentiment import get_sentiment_index_range

logger = logging.getLogger(__name__)

BULLISH_THRESHOLD = 0.15
BEARISH_THRESHOLD = -0.15
MIN_TRADING_DAYS = 30

# Nifty 50 market open: 09:00 IST = 03:30 UTC
_MARKET_OPEN_HOUR = 3
_MARKET_OPEN_MINUTE = 30


@dataclass
class BacktestResult:
    start_date: date
    end_date: date
    trading_days: int
    pearson_r: float
    pearson_p: float
    directional_accuracy: float
    avg_return_bullish: float
    avg_return_neutral: float
    avg_return_bearish: float
    n_bullish: int
    n_neutral: int
    n_bearish: int
    aligned_df: pd.DataFrame = field(repr=False)  # columns: date, msi_score, signal, next_day_return


def _signal_label(score: float) -> str:
    if score > BULLISH_THRESHOLD:
        return 'BULLISH'
    if score < BEARISH_THRESHOLD:
        return 'BEARISH'
    return 'NEUTRAL'


def run_backtest(start_date: date, end_date: date) -> Optional[BacktestResult]:
    """
    Align historical MSI scores to Nifty 50 daily price moves and compute
    correlation metrics.  Returns None if there is insufficient data.
    """
    # Fetch prices with a buffer so we can compute next-day returns for end_date
    prices = get_nifty_prices(start_date, end_date + timedelta(days=7))
    if prices.empty:
        logger.warning("No Nifty price data for %s – %s.", start_date, end_date)
        return None

    # Fetch MSI rows; extend one day either side to ensure coverage
    msi_start = datetime(start_date.year, start_date.month, start_date.day,
                         tzinfo=timezone.utc) - timedelta(days=1)
    msi_end = datetime(end_date.year, end_date.month, end_date.day,
                       tzinfo=timezone.utc) + timedelta(days=2)

    msi_rows = get_sentiment_index_range(msi_start, msi_end)
    if not msi_rows:
        logger.warning("No MSI data found for %s – %s.", start_date, end_date)
        return None

    msi_df = pd.DataFrame(msi_rows)
    msi_df['computed_at'] = pd.to_datetime(msi_df['computed_at'], utc=True)
    msi_df = msi_df.sort_values('computed_at').reset_index(drop=True)

    # Align: for each trading day T, use the last MSI score BEFORE market open,
    # then compute next-day return from T's close to (T+1)'s close.
    trading_dates = list(prices['date'])
    records = []

    for i, trading_date in enumerate(trading_dates[:-1]):
        next_date = trading_dates[i + 1]

        # Skip trading days outside the analysis window
        if trading_date < start_date or trading_date > end_date:
            continue

        market_open = pd.Timestamp(
            year=trading_date.year,
            month=trading_date.month,
            day=trading_date.day,
            hour=_MARKET_OPEN_HOUR,
            minute=_MARKET_OPEN_MINUTE,
            tz='UTC',
        )

        before_open = msi_df[msi_df['computed_at'] < market_open]
        if before_open.empty:
            continue  # no MSI signal available before this day's open

        msi_score = float(before_open.iloc[-1]['score'])

        today_rows = prices[prices['date'] == trading_date]
        next_rows = prices[prices['date'] == next_date]
        if today_rows.empty or next_rows.empty:
            continue

        today_close = float(today_rows['close'].iloc[0])
        next_close = float(next_rows['close'].iloc[0])
        next_day_return = (next_close - today_close) / today_close

        records.append({
            'date': trading_date,
            'msi_score': msi_score,
            'signal': _signal_label(msi_score),
            'next_day_return': next_day_return,
        })

    aligned = pd.DataFrame(records)

    if len(aligned) < MIN_TRADING_DAYS:
        logger.warning(
            "Only %d aligned trading days (minimum %d required). "
            "Run main.py longer to accumulate more MSI history.",
            len(aligned), MIN_TRADING_DAYS,
        )
        return None

    # ── Metrics ──────────────────────────────────────────────────────────────
    x = aligned['msi_score'].values
    y = aligned['next_day_return'].values

    pearson_r, pearson_p = stats.pearsonr(x, y)

    # Directional accuracy: among non-zero MSI days, how often does
    # sign(MSI) == sign(next_day_return)?
    non_zero = [(m, r) for m, r in zip(x, y) if m != 0]
    correct = sum(1 for m, r in non_zero if (m > 0) == (r > 0))
    directional_accuracy = correct / len(non_zero) if non_zero else 0.0

    bullish_ret = aligned.loc[aligned['signal'] == 'BULLISH', 'next_day_return']
    neutral_ret = aligned.loc[aligned['signal'] == 'NEUTRAL', 'next_day_return']
    bearish_ret = aligned.loc[aligned['signal'] == 'BEARISH', 'next_day_return']

    return BacktestResult(
        start_date=start_date,
        end_date=end_date,
        trading_days=len(aligned),
        pearson_r=float(pearson_r),
        pearson_p=float(pearson_p),
        directional_accuracy=directional_accuracy,
        avg_return_bullish=float(bullish_ret.mean()) if not bullish_ret.empty else 0.0,
        avg_return_neutral=float(neutral_ret.mean()) if not neutral_ret.empty else 0.0,
        avg_return_bearish=float(bearish_ret.mean()) if not bearish_ret.empty else 0.0,
        n_bullish=len(bullish_ret),
        n_neutral=len(neutral_ret),
        n_bearish=len(bearish_ret),
        aligned_df=aligned,
    )
