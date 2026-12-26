"""Polymarket L2 order-book backtesting starter utilities for Umbre Trading Parquet datasets."""

from .engine import BacktestComparison, run_threshold_backtest
from .fees import breakeven_win_rate, polymarket_crypto_taker_fee
from .loader import dataset_summary, iter_native_events, load_resolved_markets, verify_manifest_sha256
from .orderbook import DepthLevel, FillResult, walk_orderbook_asks

__all__ = [
    "BacktestComparison",
    "DepthLevel",
    "FillResult",
    "breakeven_win_rate",
    "dataset_summary",
    "iter_native_events",
    "load_resolved_markets",
    "polymarket_crypto_taker_fee",
    "run_threshold_backtest",
    "verify_manifest_sha256",
    "walk_orderbook_asks",
]
