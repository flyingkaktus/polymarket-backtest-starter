"""Verify manifest.json SHA-256 checksums and inspect all 20 Umbre Parquet tables."""

from __future__ import annotations

import argparse
from pathlib import Path

from umbre_backtest import dataset_summary, load_resolved_markets, verify_manifest_sha256


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect an extracted Umbre Polymarket Parquet archive.")
    parser.add_argument("dataset_dir", type=Path, help="Path containing manifest.json, data/, and quality/")
    args = parser.parse_args()

    check = verify_manifest_sha256(args.dataset_dir, only_existing=True)
    print(f"SKU: {check['sku']} | Asset: {check['asset']} | Schema v{check['schemaVersion']}")
    print(f"Verified {check['checked_files']} files | SHA-256 OK: {check['ok']}")
    if check["mismatches"]:
        raise SystemExit(f"SHA-256 mismatch on: {check['mismatches']}")

    print("\n=== Parquet Table Inventory ===")
    print(dataset_summary(args.dataset_dir).to_string(index=False))

    print("\n=== Resolved Markets ===")
    print(load_resolved_markets(args.dataset_dir).to_string(index=False))


if __name__ == "__main__":
    main()
