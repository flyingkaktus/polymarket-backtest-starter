"""Stream native/*.ndjson.gz raw events in strictly causal (receivedAtUs, ingress) order."""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

from umbre_backtest import iter_native_events


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect causal ordering across native/*.ndjson.gz files.")
    parser.add_argument("native_dir", type=Path, help="Path to the extracted native/ directory")
    parser.add_argument("--limit", type=int, default=5000, help="Max events to scan")
    args = parser.parse_args()

    sources: Counter[str] = Counter()
    last_key = (-1, -1)
    scanned = 0
    for ev in iter_native_events(args.native_dir):
        key = (int(ev.get("receivedAtUs", int(ev.get("receivedAtMs", 0)) * 1000)), int(ev.get("ingress", 0)))
        assert key >= last_key, f"Causal order violation: {key} < {last_key}"
        last_key = key
        sources[str(ev.get("source", "clob"))] += 1
        scanned += 1
        if scanned >= args.limit:
            break
    print(f"Verified causal ordering across {scanned} native events by source: {dict(sources)}")


if __name__ == "__main__":
    main()
