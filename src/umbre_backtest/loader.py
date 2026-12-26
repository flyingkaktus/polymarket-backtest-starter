"""Manifest verification, Parquet inspection, and causal native NDJSON.gz stream loading."""

from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path
from typing import Any, Iterator

import duckdb
import pandas as pd


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_manifest_sha256(dataset_dir: str | Path, only_existing: bool = True) -> dict[str, Any]:
    """Verify SHA-256 checksums listed in manifest.json against files on disk."""
    root = Path(dataset_dir)
    manifest_path = root / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"manifest.json not found in {root}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    checked = 0
    mismatches: list[str] = []
    missing: list[str] = []

    for entry in manifest.get("files", []):
        rel_path = entry["path"]
        target = root / rel_path
        if not target.exists():
            if not only_existing:
                missing.append(rel_path)
            continue
        actual = _sha256_file(target)
        checked += 1
        if actual != entry["sha256"]:
            mismatches.append(rel_path)

    return {
        "sku": manifest.get("sku"),
        "asset": manifest.get("asset"),
        "schemaVersion": manifest.get("schemaVersion"),
        "checked_files": checked,
        "missing_files": missing,
        "mismatches": mismatches,
        "ok": len(mismatches) == 0 and len(missing) == 0,
    }


def dataset_summary(dataset_dir: str | Path) -> pd.DataFrame:
    """Return row counts for every Parquet file inside data/ and quality/."""
    root = Path(dataset_dir)
    con = duckdb.connect()
    rows: list[dict[str, Any]] = []
    for folder in ("data", "quality"):
        for parquet_file in sorted((root / folder).glob("*.parquet")):
            count = con.execute(
                "SELECT COUNT(*) FROM read_parquet(?)", [str(parquet_file)]
            ).fetchone()[0]
            rows.append(
                {
                    "table": f"{folder}/{parquet_file.name}",
                    "rows": int(count),
                    "bytes": parquet_file.stat().st_size,
                }
            )
    return pd.DataFrame(rows)


def load_resolved_markets(dataset_dir: str | Path) -> pd.DataFrame:
    """Join markets.parquet and settlements.parquet with quote and trade counts."""
    root = Path(dataset_dir)
    con = duckdb.connect()
    return con.execute(
        f"""
        SELECT
            m.condition_id,
            m.slug,
            m.interval_label,
            CAST(m.market_start_ts AS BIGINT) AS market_start_ts,
            CAST(m.market_end_ts AS BIGINT) AS market_end_ts,
            s.winning_outcome,
            COUNT(DISTINCT t.id) AS trade_count,
            COUNT(DISTINCT q.id) AS quote_count
        FROM read_parquet('{root / "data/markets.parquet"}') m
        LEFT JOIN read_parquet('{root / "data/settlements.parquet"}') s USING (condition_id)
        LEFT JOIN read_parquet('{root / "data/trades.parquet"}') t USING (condition_id)
        LEFT JOIN read_parquet('{root / "data/quotes.parquet"}') q USING (condition_id)
        GROUP BY 1, 2, 3, 4, 5, 6
        ORDER BY m.interval_label, market_start_ts
        """
    ).fetchdf()


def iter_native_events(native_dir: str | Path) -> Iterator[dict[str, Any]]:
    """Yield native NDJSON.gz stream envelopes in strictly causal (receivedAtUs, ingress) order."""
    root = Path(native_dir)
    events: list[dict[str, Any]] = []
    for gz_file in sorted(root.rglob("*.ndjson.gz")):
        with gzip.open(gz_file, "rt", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                events.append(json.loads(line))
    events.sort(
        key=lambda ev: (
            int(ev.get("receivedAtUs", int(ev.get("receivedAtMs", 0)) * 1000)),
            int(ev.get("ingress", 0)),
        )
    )
    yield from events
