#!/usr/bin/env python3
"""
Backtest the MSI signal against historical Nifty 50 daily price moves.

Usage (from repo root, venv active, Postgres container running):
    python scripts/run_backtest.py --from 2024-01-01 --to 2024-12-31
"""
import argparse
import logging
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backtest.correlation import run_backtest, MIN_TRADING_DAYS

logging.basicConfig(level=logging.WARNING, format='%(levelname)s: %(message)s')


def main() -> None:
    parser = argparse.ArgumentParser(description='Backtest MSI vs Nifty 50 returns')
    parser.add_argument('--from', dest='start', required=True,
                        metavar='YYYY-MM-DD', help='Start date (inclusive)')
    parser.add_argument('--to', dest='end', required=True,
                        metavar='YYYY-MM-DD', help='End date (inclusive)')
    args = parser.parse_args()

    try:
        start_date = date.fromisoformat(args.start)
        end_date = date.fromisoformat(args.end)
    except ValueError as exc:
        print(f"Error: invalid date — {exc}", file=sys.stderr)
        sys.exit(1)

    if start_date >= end_date:
        print("Error: --from must be earlier than --to", file=sys.stderr)
        sys.exit(1)

    result = run_backtest(start_date, end_date)

    if result is None:
        print(
            f"Warning: insufficient aligned trading days for a meaningful backtest "
            f"(need at least {MIN_TRADING_DAYS}). "
            "Run main.py for longer to accumulate MSI history."
        )
        sys.exit(0)

    total = result.n_bullish + result.n_neutral + result.n_bearish
    pct_b = result.n_bullish / total * 100 if total else 0.0
    pct_n = result.n_neutral / total * 100 if total else 0.0
    pct_be = result.n_bearish / total * 100 if total else 0.0

    print(f"=== MSI Backtest: {start_date} to {end_date} ===")
    print(f"Trading days analysed: {result.trading_days}")
    print(
        f"Pearson correlation (MSI vs next-day return): "
        f"{result.pearson_r:.3f}  (p={result.pearson_p:.3f})"
    )
    print(f"Directional accuracy: {result.directional_accuracy * 100:.1f}%")
    print()
    print("Returns by signal:")
    print(f"  BULLISH (MSI > 0.15):  avg {result.avg_return_bullish:+.2%}  ({result.n_bullish} days)")
    print(f"  NEUTRAL:               avg {result.avg_return_neutral:+.2%}  ({result.n_neutral} days)")
    print(f"  BEARISH (MSI < -0.15): avg {result.avg_return_bearish:+.2%}  ({result.n_bearish} days)")
    print()
    print("Signal distribution:")
    print(f"  BULLISH: {pct_b:.0f}%  NEUTRAL: {pct_n:.0f}%  BEARISH: {pct_be:.0f}%")


if __name__ == '__main__':
    main()
