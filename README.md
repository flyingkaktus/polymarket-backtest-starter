# Polymarket Backtest Starter (Python · DuckDB · L2 Order Book)

Open-source Python starter kit for **Polymarket backtesting** on real Level-2 order books, binary `$0/$1` settlements, dynamic probability-dependent crypto taker fees, and microsecond causal event streams.

- **Interactive L2 Replay (no login):** [umbre.trading/polymarket-backtesting](https://umbre.trading/polymarket-backtesting)
- **Hugging Face Parquet Sample (20 tables, instant preview):** [huggingface.co/datasets/AM20241/polymarket-btc-backtesting-sample](https://huggingface.co/datasets/AM20241/polymarket-btc-backtesting-sample)
- **Free Weekly 1-Hour BTC Archive (Parquet + native NDJSON.gz):** [umbre.trading/free-polymarket-btc-backtesting-data](https://umbre.trading/free-polymarket-btc-backtesting-data)
- **Multi-Day BTC, ETH & SOL Archives (1d–30d):** [umbre.trading/polymarket-crypto-backtesting-data](https://umbre.trading/polymarket-crypto-backtesting-data)
- **Versioned Rust Simulation REST API (OpenAPI 3.1):** [umbre.trading/api-ai-agents](https://umbre.trading/api-ai-agents)

---

## Why Naive Mid-Price Backtests Fail on Polymarket

Standard price-line backtests assume instant fills at `(bid + ask) / 2`, zero dynamic taker fees, and infinite ask depth. On short-dated Polymarket crypto markets (`btc-updown-5m-*`, `btc-updown-15m-*`), real execution friction removes **18% to 35%** of gross paper PnL.

Reproducible benchmark on Umbre's published 1-hour free BTC archive (`2026-12-20 23:00 – 2026-12-21 00:00 UTC`, **16 resolved markets**, **227,980 quotes**, **20,366 trades**, **191,280 L2 book deltas**, **0 capture gaps**, 100 shares per signal at threshold `p >= 0.70`, 13 wins / 3 losses):

| Execution Model | Sample Net PnL (100 sh) | Drag vs. Naive Mid | Gross PnL Eroded |
|---|---:|---:|---:|
| Naive mid-price `(bid + ask) / 2`, 0 fee | **+$116.50** | $0.00 | 0.0% |
| Executable best ask, 0 fee | **+$106.00** | -$10.50 | -9.0% |
| Best ask + dynamic crypto taker fee | **+$95.57** | -$20.93 | -18.0% |
| Best ask + 1¢ latency/depth slippage + fee | **+$79.57** | -$36.93 | -31.7% |

### L2 Depth Slippage by Order Size (`examples/03_l2_depth_and_execution_traces.py`)

Walking the actual ask ladder in `data/orderbook-depth-levels.parquet` across the same 1-hour BTC sample:

| Order Size (Shares) | Full-Fill Rate | Avg VWAP Slippage vs. Best Ask |
|---:|---:|---:|
| 100 | 100.0% | 7.19 bps |
| 500 | 100.0% | 29.43 bps |
| 2,500 | 100.0% | 115.18 bps |
| 5,000 | 100.0% | 230.22 bps |

*(Educational execution-sensitivity benchmark on 1 historical UTC hour — not investment advice or a live trading strategy.)*

---

## Quickstart

### 1. Install dependencies

```bash
git clone https://github.com/flyingkaktus/polymarket-backtest-starter.git
cd polymarket-backtest-starter
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

### 2. Get the free 1-hour Polymarket BTC dataset

1. Load the public 20-table Parquet sample directly from **[Hugging Face (AM20241/polymarket-btc-backtesting-sample)](https://huggingface.co/datasets/AM20241/polymarket-btc-backtesting-sample)** via `huggingface_hub.snapshot_download("AM20241/polymarket-btc-backtesting-sample", repo_type="dataset", local_dir="sample_data")`, **or** download the latest weekly 1-hour BTC archive (including raw `native/*.ndjson.gz` streams) at **[umbre.trading/free-polymarket-btc-backtesting-data](https://umbre.trading/free-polymarket-btc-backtesting-data)** (no account or payment required).
2. Extract it into `./sample_data`:

```bash
mkdir -p sample_data
tar -xzf umbre-polymarket-btc-free-*.tar.gz -C sample_data
```

### 3. Verify SHA-256 checksums and run the L2 vs. mid-price benchmark

```bash
python examples/01_inspect_dataset.py ./sample_data
python examples/02_midprice_vs_l2_backtest.py ./sample_data
python examples/03_l2_depth_and_execution_traces.py ./sample_data
```

### 4. Open the Jupyter walkthrough

```bash
jupyter notebook notebooks/polymarket_backtesting_quickstart.ipynb
```

---

## Included Modules

| Path | Description |
|---|---|
| `src/umbre_backtest/fees.py` | Polymarket probability-dependent crypto taker fee curve & breakeven win-rate helper |
| `src/umbre_backtest/orderbook.py` | Full L2 ask ladder walker (`walk_orderbook_asks`) computing VWAP fill, worst fill, and slippage |
| `src/umbre_backtest/loader.py` | `manifest.json` SHA-256 verifier, DuckDB table inventory, and causal `(receivedAtUs, ingress)` `NDJSON.gz` reader |
| `src/umbre_backtest/engine.py` | Reproducible mid-price vs. L2 ask + dynamic taker fee comparison engine |
| `examples/01_inspect_dataset.py` | Audit manifest checksums, table row counts, quality gaps, and resolved markets |
| `examples/02_midprice_vs_l2_backtest.py` | Threshold sweep (`0.60`–`0.80`) reproducing the interactive chart on `umbre.trading` |
| `examples/03_l2_depth_and_execution_traces.py` | L2 depth slippage benchmark for 100 to 5,000 share orders |
| `examples/04_native_ndjson_replay.py` | Strictly causal microsecond replay across `native/*.ndjson.gz` CLOB & spot feeds |
| `notebooks/polymarket_backtesting_quickstart.ipynb` | End-to-end interactive Jupyter notebook |

---

## Umbre Polymarket Archive Schema (20 Parquet Tables + Native Streams)

Every free weekly sample and commercial BTC/ETH/SOL package contains the same normalized tables:

- **Core market & resolution tables:** `data/markets.parquet`, `data/tokens.parquet`, `data/settlements.parquet`, `data/market-config-snapshots.parquet`
- **Quotes, trades & L2 order books:** `data/quotes.parquet`, `data/trades.parquet`, `data/orderbook-checkpoints.parquet`, `data/orderbook-depth-levels.parquet`, `data/orderbook-deltas.parquet`
- **Execution traces & features:** `data/threshold-events.parquet`, `data/execution-traces.parquet`, `data/reference-ticks.parquet`, `data/feature-snapshots.parquet`, `data/capture-heartbeats.parquet`, `data/stream-telemetry.parquet`, `data/chainlink-ticks.parquet`
- **Explicit data-quality audit logs:** `quality/gaps.parquet`, `quality/connection-events.parquet`, `quality/density-evaluations.parquet`, `quality/readiness.parquet`
- **Native 5-minute raw streams:** `native/*.ndjson.gz` (CLOB WebSocket frames) plus extended `native/{clob-control,coinbase,kraken,binance,gamma,fx-usdt,kraken-usdt,books}/*.ndjson.gz` with microsecond `receivedAtUs` and monotonic `ingress` ordering.

---

## Further Reading

- [How to Backtest Polymarket Strategies Without Lookahead Bias](https://umbre.trading/blog/polymarket-backtesting-guide)
- [Why Mid-Price Charts Break Polymarket 5m & 15m BTC Backtests](https://umbre.trading/blog/polymarket-orderbook-vs-midprice-backtesting)
- [Backtesting Polymarket Parquet Data in Python with DuckDB and Pandas](https://umbre.trading/blog/polymarket-parquet-python-duckdb-backtest)
- [Modeling Polymarket Maker vs. Taker Fees, Slippage, and Binary Settlement](https://umbre.trading/blog/polymarket-fees-slippage-binary-resolution)

## License

Code in this repository is licensed under the [MIT License](LICENSE). Market datasets downloaded from Umbre Trading remain governed by the license in each archive's `manifest.json` and [umbre.trading/legal/terms](https://umbre.trading/legal/terms).
