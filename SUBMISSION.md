# AI4Finance Open Trading Challenge — Submission

**Strategy:** Trend Core-Satellite on FinRL-X (FinRL-Trading)
**Account:** Alpaca Paper, $100,000 start, fully automated by GitHub Actions
**Live record:** 2026-11-05 → 2026-12-18 (New York dates), **31 trading days**
**Strategy logic frozen:** `src/strategies/trend_core_satellite.py` has not changed since commit `ebe2b0b` (v1.0.0, 2026-11-01 UTC).

![Equity curve vs SPY](submission/equity_curve.png)

## Results (Alpaca Paper, daily close)

Source: Alpaca `GET /v2/account/portfolio/history` (timeframe 1D) for the strategy and Alpaca market data SPY daily bars (SIP feed, split/dividend-adjusted) for the benchmark. Base = close of 2026-11-04, the last close before the first live fills on 2026-11-05.

| Metric | Strategy | SPY (buy & hold) |
|---|---|---|
| Total return | **-4.07%** | -4.83% |
| Excess return vs SPY | **+0.76 pp** | – |
| Max drawdown | **-5.52%** | -10.20% |
| Annualised volatility | 9.16% | 29.55% |
| Sharpe (daily, ann., rf = 0) | -3.64 | -1.22 |
| Sortino (daily, ann., target 0) | -4.31 | -1.68 |
| Daily return std | 0.58% | 1.86% |
| Best / worst day | +1.30% / -1.53% | +4.71% / -4.41% |
| Up days | 45.2% | 45.2% |
| Stability (R² of log equity vs time) | 0.81 | 0.44 |
| Beta to SPY / correlation | 0.26 / 0.83 | – |
| Trading days | 31 | 31 |
| Ending equity | $95,927.65 | – |

Reading the numbers: over a short window with a falling market, both Sharpe ratios are negative. A lower-volatility portfolio with a small negative mean shows a *more* negative Sharpe/Sortino than a high-volatility one, so these two ratios are not informative here. The strategy did what it is designed to do: about one third of SPY's volatility, about half of SPY's drawdown, and a smaller loss than the benchmark.

Files:
- [`submission/equity_daily.csv`](submission/equity_daily.csv) — daily equity, returns, cumulative return, drawdown, SPY close and normalised curves
- [`submission/trade_log.csv`](submission/trade_log.csv) — every filled order (19 orders, 57 partial-fill records) with fill time (UTC), price, quantity, notional
- [`submission/equity_curve.png`](submission/equity_curve.png) — strategy vs SPY, normalised to 100, with drawdowns
- [`submission/metrics.json`](submission/metrics.json) — all metrics above
- [`submission/raw/`](submission/raw/) — unmodified Alpaca API responses the files above are built from
- Running logs written by the bot itself: [`logs/decisions.csv`](logs/decisions.csv), [`logs/trades.csv`](logs/trades.csv), [`results/`](results/)

## Strategy

**Why this design.** Our stock-selection research (LightGBM cross-sectional model) showed no reliable edge (IC 0.0085, Sharpe 0.36 in 2016–2026), and a re-implemented FinRL-X Adaptive Rotation lost its edge once the symbol list was made unbiased. We therefore target the challenge's risk-adjusted scoring with a simple, robust multi-asset trend portfolio. Details: [STRATEGY.md](STRATEGY.md).

**Universe (6 ETFs).** SPY (US equities), GLD (gold), IEF (7–10y Treasuries), TLT (20y+ Treasuries), DBC (commodities), BIL (T-bills, cash sleeve).

**Signals** (daily closes from Yahoo Finance, decided at the close and traded the next session):

| Sleeve | Assets | Rule |
|---|---|---|
| Core 60% | SPY | 100% of the sleeve when SPY > its 200-day MA, 30% of the sleeve when below |
| Satellite 40% | GLD, IEF, TLT, DBC | Each held only when above its own 200-day MA; inverse 60-day-volatility weights; decided on the first trading day of each week |
| Overlay | whole book | 12% annual volatility target (20-day realised), never leveraged; the scaler only changes when it moves by more than 10% |
| Cash | BIL | remainder, plus a 1% USD buffer |

**Risk controls.**
- Trend filter on every risky asset (the main drawdown control).
- Portfolio volatility target 12%, capped at 1× (no leverage, no shorting, long-only ETFs).
- Rebalance only when the target changes or any position drifts more than 2% from target (limits turnover and costs).
- Runner refuses to run unless the endpoint is the Alpaca **paper** URL.
- Fractional market orders, DAY time-in-force; retries with back-off on API errors.

**Execution schedule (GitHub Actions, [`trade.yml`](.github/workflows/trade.yml)).**
- 14:45 UTC Mon–Fri (09:45 New York in winter): compute target weights, compare with live positions, rebalance if needed, log the decision and orders.
- 21:15 UTC Mon–Fri (after the close): equity snapshot only.
- Each run commits its logs back to the repo, so the log history is public and time-stamped.
- GitHub's scheduler often starts these runs late (most fills were around 10:40 New York; some runs started hours late, see below).

**No manual intervention.** The trading workflow was triggered by hand only once, on 2026-11-01 UTC, as a pre-launch dry run before the live start (the runner forces dry-run mode before 2026-11-05). Every run during the live period was a scheduled run. No orders were placed by hand; all 19 filled orders in `trade_log.csv` come from the bot.

## Operational incidents and post-launch fixes (full disclosure)

The strategy file was never changed. Two bugs in the surrounding plumbing were fixed during the live period, as allowed by the freeze policy in [CHANGELOG.md](CHANGELOG.md):

| Date (UTC) | Commit | What happened | Fix |
|---|---|---|---|
| 2026-12-06 | `d1f78d2` | 7 scheduled runs failed between 2026-11-16 and 2026-12-04 on intermittent Yahoo Finance download failures (yfinance cache lock, "database is locked"); the job stopped before placing orders on those days | Serial download and fail loudly on missing data (`scripts/data.py`) |
| 2026-12-12 | `7d23e3e`, `23e9383` | Late-starting scheduled runs reached Alpaca after the close; the runner skipped the orders each day, so the SPY reduction signalled on 2026-12-07 (SPY 52.9% → 17.8%) was not executed for a week | New `queue` mode: when the market is closed, DAY market orders are queued for the next open, and the target is saved only when orders were actually placed (`src/trading/alpaca_manager.py`, `scripts/run_daily.py`). The pending rebalance (plus new IEF/TLT satellite weights) filled at the 2026-12-15 open |

## Reproduction

```bash
git clone https://github.com/pickupmicro/finrl-trend-core-satellite && cd finrl-trend-core-satellite
python3.12 -m venv .venv && . .venv/bin/activate
pip install -r requirements-live.txt pytest        # pinned versions used by the live bot and CI

python -m pytest -q tests                           # unit tests (synthetic data, seed 42)
python -m scripts.backtest --start 2008-01-01       # historical backtest (10 bp costs, 1-day lag)
APCA_API_KEY=... APCA_API_SECRET=... python -m scripts.run_daily --dry-run   # today's target, no orders

# Rebuild this submission's files from the saved Alpaca responses (offline, deterministic):
pip install matplotlib
python submission/build_submission.py

# Re-download the Alpaca record yourself (read-only GET requests):
APCA_API_KEY=... APCA_API_SECRET=... python submission/export_alpaca.py --out submission/raw
# or run the manual "export-submission-data" workflow in GitHub Actions
```

**Determinism and seeds.** The strategy uses no randomness: weights are a pure function of the price history, and the live signal for a date equals the backtest signal for that date. The only random numbers are in the tests (`numpy.random.default_rng(42)`). Backtest results can shift slightly if Yahoo Finance revises historical prices.

**Requirements.** `requirements-live.txt` holds the exact pinned packages used live and in CI (Python 3.12). `requirements.txt` is the broader, unpinned FinRL-X framework list (includes torch, LightGBM, etc.) and is not needed to run this strategy.

## Historical backtest (for context, not part of the live score)

2008-01 → 2026-10, 10 bp per unit turnover, 1-day execution lag: CAGR 7.0%, Sharpe 0.98, max drawdown -12.0% (SPY: 11.1%, 0.63, -51.9%). All 144 parameter variants tested beat SPY on Sharpe. Past results do not guarantee future performance.
