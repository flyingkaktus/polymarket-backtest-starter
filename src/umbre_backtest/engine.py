"""Reproducible mid-price vs. L2 ask + dynamic taker fee Polymarket backtest engine."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import duckdb
import pandas as pd

from .fees import polymarket_crypto_taker_fee


@dataclass(frozen=True)
class BacktestComparison:
    threshold: float
    shares_per_trade: float
    trades: int
    wins: int
    win_rate_pct: float
    avg_spread: float
    naive_mid_pnl: float
    best_ask_pnl: float
    ask_with_fee_pnl: float
    ask_with_slippage_and_fee_pnl: float
    ledger: pd.DataFrame

    @property
    def fee_and_spread_drag_pct(self) -> float:
        if self.naive_mid_pnl <= 0:
            return 0.0
        return ((self.ask_with_fee_pnl - self.naive_mid_pnl) / self.naive_mid_pnl) * 100.0


def run_threshold_backtest(
    dataset_dir: str | Path,
    *,
    threshold: float = 0.70,
    shares_per_trade: float = 100.0,
    start_buffer_ms: int = 60_000,
    end_buffer_ms: int = 60_000,
    extra_slippage_ticks: float = 0.01,
    fee_rate: float = 0.25,
) -> BacktestComparison:
    """Compare naive mid-price execution against L2 ask + dynamic Polymarket taker fees.

    Rule: in each settled market, buy `shares_per_trade` of the first outcome whose
    mid-price reaches `threshold` inside [market_start_ts + start_buffer_ms,
    market_end_ts - end_buffer_ms], then hold to binary $0/$1 settlement.
    """
    root = Path(dataset_dir)
    con = duckdb.connect()
    df = con.execute(
        f"""
        WITH candidates AS (
            SELECT
                m.condition_id,
                m.slug,
                m.interval_label,
                q.outcome AS entry_outcome,
                s.winning_outcome,
                CAST(q.ts_ms AS BIGINT) - CAST(m.market_start_ts AS BIGINT) AS offset_ms,
                CAST(q.bid AS DOUBLE) AS bid,
                CAST(q.ask AS DOUBLE) AS ask,
                (CAST(q.bid AS DOUBLE) + CAST(q.ask AS DOUBLE)) / 2.0 AS mid,
                ROW_NUMBER() OVER (
                    PARTITION BY q.condition_id
                    ORDER BY CAST(q.ts_ms AS BIGINT), q.id
                ) AS rn
            FROM read_parquet('{root / "data/quotes.parquet"}') q
            JOIN read_parquet('{root / "data/markets.parquet"}') m USING (condition_id)
            JOIN read_parquet('{root / "data/settlements.parquet"}') s USING (condition_id)
            WHERE q.bid != '' AND q.ask != ''
              AND CAST(q.bid AS DOUBLE) > 0 AND CAST(q.ask AS DOUBLE) < 1
              AND CAST(q.ask AS DOUBLE) > CAST(q.bid AS DOUBLE)
              AND CAST(q.ts_ms AS BIGINT) >= CAST(m.market_start_ts AS BIGINT) + ?
              AND CAST(q.ts_ms AS BIGINT) <= CAST(m.market_end_ts AS BIGINT) - ?
              AND (CAST(q.bid AS DOUBLE) + CAST(q.ask AS DOUBLE)) / 2.0 >= ?
        )
        SELECT
            condition_id, slug, interval_label, entry_outcome, winning_outcome,
            offset_ms, bid, ask, mid
        FROM candidates
        WHERE rn = 1
        ORDER BY interval_label, slug
        """,
        [start_buffer_ms, end_buffer_ms, threshold],
    ).fetchdf()

    if df.empty:
        return BacktestComparison(
            threshold=threshold,
            shares_per_trade=shares_per_trade,
            trades=0,
            wins=0,
            win_rate_pct=0.0,
            avg_spread=0.0,
            naive_mid_pnl=0.0,
            best_ask_pnl=0.0,
            ask_with_fee_pnl=0.0,
            ask_with_slippage_and_fee_pnl=0.0,
            ledger=df,
        )

    df["payout"] = (df["entry_outcome"] == df["winning_outcome"]).astype(float)
    df["spread"] = df["ask"] - df["bid"]
    df["taker_fee_usd"] = [
        polymarket_crypto_taker_fee(float(p), shares_per_trade, fee_rate=fee_rate)
        for p in df["ask"]
    ]
    df["naive_mid_pnl"] = (df["payout"] - df["mid"]) * shares_per_trade
    df["best_ask_pnl"] = (df["payout"] - df["ask"]) * shares_per_trade
    df["ask_with_fee_pnl"] = df["best_ask_pnl"] - df["taker_fee_usd"]
    slipped_ask = (df["ask"] + extra_slippage_ticks).clip(upper=0.99)
    df["ask_with_slippage_and_fee_pnl"] = (
        (df["payout"] - slipped_ask) * shares_per_trade - df["taker_fee_usd"]
    )

    wins = int((df["payout"] == 1.0).sum())
    trades = int(len(df))
    return BacktestComparison(
        threshold=threshold,
        shares_per_trade=shares_per_trade,
        trades=trades,
        wins=wins,
        win_rate_pct=round((wins / trades) * 100.0, 1),
        avg_spread=round(float(df["spread"].mean()), 4),
        naive_mid_pnl=round(float(df["naive_mid_pnl"].sum()), 2),
        best_ask_pnl=round(float(df["best_ask_pnl"].sum()), 2),
        ask_with_fee_pnl=round(float(df["ask_with_fee_pnl"].sum()), 2),
        ask_with_slippage_and_fee_pnl=round(float(df["ask_with_slippage_and_fee_pnl"].sum()), 2),
        ledger=df,
    )
