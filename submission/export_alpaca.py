"""Read-only export of the Alpaca Paper record used for the AI4Finance submission.

Makes GET requests only (no orders, no account changes):
  - /v2/account                         account summary
  - /v2/account/portfolio/history       daily equity (1D) from START
  - /v2/orders?status=closed            all closed orders (filled / canceled)
  - /v2/account/activities/FILL         fill-level executions with prices
  - data API /v2/stocks/bars SPY 1Day   benchmark closes

Usage:  APCA_API_KEY=... APCA_API_SECRET=... python submission/export_alpaca.py --out submission/raw
"""
import argparse
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

TRADE = os.environ.get("APCA_BASE_URL", "https://paper-api.alpaca.markets").rstrip("/")
DATA = "https://data.alpaca.markets"
START = os.environ.get("EXPORT_START", "2026-11-04")
H = {"APCA-API-KEY-ID": os.environ["APCA_API_KEY"], "APCA-API-SECRET-KEY": os.environ["APCA_API_SECRET"]}
assert "paper" in TRADE, "paper endpoint only"


def get(url, **params):
    r = requests.get(url, headers=H, params=params, timeout=30)
    r.raise_for_status()
    return r.json()


def main(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    today = datetime.now(timezone.utc).date().isoformat()
    dump = lambda name, obj: (out / name).write_text(json.dumps(obj, indent=1, default=str))

    acct = get(f"{TRADE}/v2/account")
    dump("account.json", {k: acct.get(k) for k in ("status", "currency", "equity", "last_equity", "cash",
                                                   "portfolio_value", "created_at", "multiplier")})
    dump("portfolio_history.json", get(f"{TRADE}/v2/account/portfolio/history", timeframe="1D",
                                       start=f"{START}T00:00:00Z", end=f"{today}T23:59:59Z"))

    orders, after = [], f"{START}T00:00:00Z"
    while True:
        page = get(f"{TRADE}/v2/orders", status="closed", after=after, direction="asc", limit=500, nested="true")
        if not page:
            break
        orders += page
        if len(page) < 500:
            break
        after = page[-1]["submitted_at"]
    dump("orders.json", orders)

    fills, token = [], None
    while True:
        p = {"after": f"{START}T00:00:00Z", "direction": "asc", "page_size": 100}
        if token:
            p["page_token"] = token
        page = get(f"{TRADE}/v2/account/activities/FILL", **p)
        if not page:
            break
        fills += page
        if len(page) < 100:
            break
        token = page[-1]["id"]
    dump("fills.json", fills)

    end = (datetime.now(timezone.utc) - timedelta(minutes=20)).isoformat(timespec="seconds").replace("+00:00", "Z")
    bars = {}
    for feed in ("sip", "iex"):
        try:
            bars = get(f"{DATA}/v2/stocks/bars", symbols="SPY", timeframe="1Day", start=f"{START}T00:00:00Z",
                       end=end, adjustment="all", feed=feed, limit=1000)
            bars["feed"] = feed
            break
        except requests.HTTPError as e:
            print(f"bars feed={feed} failed: {e}")
    dump("spy_bars.json", bars)
    print(f"orders={len(orders)} fills={len(fills)} spy_bars={len((bars.get('bars') or {}).get('SPY', []))}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="submission/raw")
    main(Path(ap.parse_args().out))
