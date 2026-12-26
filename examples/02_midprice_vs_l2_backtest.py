"""Reproduce the Mid-Price vs. L2 Ask + Dynamic Taker Fee sweep shown on umbre.trading/polymarket-backtesting."""

from __future__ import annotations

import argparse
from pathlib import Path

from umbre_backtest import run_threshold_backtest


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare naive mid-price vs. realistic L2 execution on Polymarket.")
    parser.add_argument("dataset_dir", type=Path, help="Path containing data/*.parquet")
    parser.add_argument("--shares", type=float, default=100.0, help="Shares per trade (default: 100)")
    args = parser.parse_args()

    print(
        f"{'Thresh':>6} | {'Trades':>6} | {'Win%':>6} | {'Spread':>7} | "
        f"{'Mid PnL':>9} | {'Ask PnL':>9} | {'Ask+Fee':>9} | {'Ask+1c+Fee':>10}"
    )
    print("-" * 82)
    for thresh in (0.60, 0.65, 0.70, 0.75, 0.80):
        res = run_threshold_backtest(args.dataset_dir, threshold=thresh, shares_per_trade=args.shares)
        print(
            f"{res.threshold:6.2f} | {res.trades:6d} | {res.win_rate_pct:5.1f}% | "
            f"{res.avg_spread:7.4f} | {res.naive_mid_pnl:+9.2f} | {res.best_ask_pnl:+9.2f} | "
            f"{res.ask_with_fee_pnl:+9.2f} | {res.ask_with_slippage_and_fee_pnl:+10.2f}"
        )


if __name__ == "__main__":
    main()
