from __future__ import annotations

import gzip
import hashlib
import json
import os
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from umbre_backtest import (
    DepthLevel,
    breakeven_win_rate,
    iter_native_events,
    polymarket_crypto_taker_fee,
    run_threshold_backtest,
    verify_manifest_sha256,
    walk_orderbook_asks,
)


def test_dynamic_crypto_taker_fee_peaks_at_fifty_cents() -> None:
    fee_50 = polymarket_crypto_taker_fee(0.50, 100.0)
    fee_75 = polymarket_crypto_taker_fee(0.75, 100.0)
    fee_95 = polymarket_crypto_taker_fee(0.95, 100.0)
    assert fee_50 == pytest.approx(0.78125, rel=1e-5)
    assert fee_50 > fee_75 > fee_95 > 0.0
    assert breakeven_win_rate(0.70, fee_75 / 100.0) > 0.70


def test_walk_orderbook_asks_computes_exact_vwap_and_slippage() -> None:
    levels = [
        DepthLevel(price=0.71, size=60.0),
        DepthLevel(price=0.72, size=100.0),
        DepthLevel(price=0.75, size=50.0),
    ]
    fill = walk_orderbook_asks(levels, target_shares=100.0)
    assert fill.fully_filled is True
    assert fill.best_price == pytest.approx(0.71)
    assert fill.worst_fill_price == pytest.approx(0.72)
    assert fill.avg_fill_price == pytest.approx((60 * 0.71 + 40 * 0.72) / 100.0)
    assert fill.slippage == pytest.approx(fill.avg_fill_price - 0.71)

    partial = walk_orderbook_asks(levels, target_shares=500.0)
    assert partial.fully_filled is False
    assert partial.filled_shares == pytest.approx(210.0)
    assert partial.unfilled_shares == pytest.approx(290.0)


def test_synthetic_parquet_backtest_and_manifest_verification(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    data_dir.mkdir()

    pq.write_table(
        pa.table(
            {
                "condition_id": ["c1", "c2"],
                "slug": ["btc-updown-5m-1", "btc-updown-5m-2"],
                "interval_label": ["5m", "5m"],
                "market_start_ts": ["1000000", "2000000"],
                "market_end_ts": ["1300000", "2300000"],
            }
        ),
        data_dir / "markets.parquet",
    )
    pq.write_table(
        pa.table(
            {
                "condition_id": ["c1", "c2"],
                "winning_outcome": ["Up", "Down"],
            }
        ),
        data_dir / "settlements.parquet",
    )
    pq.write_table(
        pa.table(
            {
                "id": ["1", "2"],
                "condition_id": ["c1", "c2"],
                "ts_ms": ["1065000", "2070000"],
                "outcome": ["Up", "Up"],
                "bid": ["0.70", "0.74"],
                "ask": ["0.72", "0.76"],
            }
        ),
        data_dir / "quotes.parquet",
    )

    manifest_files = []
    for p in sorted(data_dir.glob("*.parquet")):
        manifest_files.append(
            {
                "path": f"data/{p.name}",
                "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
            }
        )
    (tmp_path / "manifest.json").write_text(
        json.dumps({"sku": "synthetic-test", "asset": "btc", "schemaVersion": 4, "files": manifest_files}),
        encoding="utf-8",
    )

    verified = verify_manifest_sha256(tmp_path)
    assert verified["ok"] is True
    assert verified["checked_files"] == 3

    res = run_threshold_backtest(tmp_path, threshold=0.70, shares_per_trade=100.0)
    assert res.trades == 2
    assert res.wins == 1
    assert res.win_rate_pct == 50.0
    assert res.naive_mid_pnl > res.best_ask_pnl > res.ask_with_fee_pnl > res.ask_with_slippage_and_fee_pnl


def test_causal_native_ndjson_replay(tmp_path: Path) -> None:
    native_dir = tmp_path / "native"
    native_dir.mkdir()
    lines = [
        {"source": "clob", "receivedAtUs": 200, "ingress": 2},
        {"source": "coinbase", "receivedAtUs": 100, "ingress": 1},
        {"source": "clob", "receivedAtUs": 100, "ingress": 3},
    ]
    with gzip.open(native_dir / "segment.ndjson.gz", "wt", encoding="utf-8") as handle:
        for row in lines:
            handle.write(json.dumps(row) + "\n")

    ordered = list(iter_native_events(native_dir))
    assert [(e["receivedAtUs"], e["ingress"]) for e in ordered] == [(100, 1), (100, 3), (200, 2)]


@pytest.mark.skipif(not os.environ.get("UMBRE_SAMPLE_DIR"), reason="Set UMBRE_SAMPLE_DIR to run real-archive test")
def test_real_umbre_btc_sample_matches_published_benchmarks() -> None:
    sample_dir = Path(os.environ["UMBRE_SAMPLE_DIR"])
    res = run_threshold_backtest(sample_dir, threshold=0.70, shares_per_trade=100.0)
    assert res.trades == 16
    assert res.wins == 13
    assert res.naive_mid_pnl == pytest.approx(116.50)
    assert res.best_ask_pnl == pytest.approx(106.00)
    assert res.ask_with_fee_pnl == pytest.approx(95.57)
    assert res.ask_with_slippage_and_fee_pnl == pytest.approx(79.57)
