# Changelog
## v1.0.0 — strategy frozen at live start
- Trend Core-Satellite strategy, daily runner, GitHub Actions schedule, tests.
- After live start: bug fixes only, each logged here with date and reason.

## Post-launch fixes (strategy file unchanged)
- 2026-12-06 (`d1f78d2`): data loader — serial Yahoo download and fail loudly on missing data, after intermittent Yahoo download failures ("database is locked" in the yfinance cache) stopped 7 scheduled runs (2026-11-16 to 2026-12-04).
- 2026-12-12 (`7d23e3e`, `23e9383`): execution — late-starting scheduled runs found the market closed and skipped orders; added `queue` mode (DAY market orders queued for the next open) and save `last_target` only when orders were placed.
- 2026-12-21: added `submission/` (read-only Alpaca export, submission files) and SUBMISSION.md. No trading code changed.
