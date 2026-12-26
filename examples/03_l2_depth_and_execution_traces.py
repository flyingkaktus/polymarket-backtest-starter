"""Walk real L2 orderbook-depth-levels.parquet ladders for different order sizes."""

from __future__ import annotations

import argparse
from pathlib import Path

import duckdb

from umbre_backtest import DepthLevel, walk_orderbook_asks


def main() -> None:
    parser = argparse.ArgumentParser(description="Measure L2 ask-depth slippage across order sizes.")
    parser.add_argument("dataset_dir", type=Path, help="Path containing data/*.parquet")
    args = parser.parse_args()

    con = duckdb.connect()
    levels_df = con.execute(
        f"""
        SELECT snapshot_id, CAST(price AS DOUBLE) AS price, CAST(size AS DOUBLE) AS size
        FROM read_parquet('{args.dataset_dir / "data/orderbook-depth-levels.parquet"}')
        WHERE LOWER(side) = 'ask' AND price != '' AND size != ''
        ORDER BY snapshot_id, CAST(level_index AS INTEGER)
        """
    ).fetchdf()

    grouped = [
        [DepthLevel(price=float(r.price), size=float(r.size)) for r in grp.itertuples()]
        for _, grp in levels_df.groupby("snapshot_id", sort=False)
    ]
    print(f"Evaluated {len(grouped)} L2 ask snapshots from orderbook-depth-levels.parquet:")
    for size in (100.0, 500.0, 2_500.0, 5_000.0):
        fills = [walk_orderbook_asks(levels, size) for levels in grouped]
        full_pct = sum(1 for f in fills if f.fully_filled) / max(1, len(fills)) * 100
        avg_slip_bps = sum(f.slippage for f in fills if f.filled_shares > 0) / max(1, len(fills)) * 10_000
        print(
            f"  size={size:7.0f} shares | full-fill rate={full_pct:5.1f}% | "
            f"avg VWAP slippage vs best ask={avg_slip_bps:6.2f} bps"
        )


if __name__ == "__main__":
    main()
