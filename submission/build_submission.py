"""Rebuild equity_daily.csv, trade_log.csv, metrics.json and equity_curve.png from submission/raw/*.json.
Usage: python submission/build_submission.py   (needs numpy, pandas, matplotlib; no network, deterministic)"""
import json, numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
from pathlib import Path
HERE = Path(__file__).resolve().parent
OUT = str(HERE) + "/"
RAW = str(HERE / "raw") + "/"
p = json.load(open(RAW + "portfolio_history.json"))
eq = pd.DataFrame({"equity": p["equity"]}, index=pd.to_datetime(p["timestamp"], unit="s", utc=True).tz_convert("America/New_York").date)
eq.index = pd.to_datetime(eq.index); eq.index.name = "date"
spy = pd.Series({pd.Timestamp(b["t"][:10]): b["c"] for b in json.load(open(RAW + "spy_bars.json"))["bars"]["SPY"]}, name="spy_close")
base = pd.Timestamp("2026-11-04")                         # last close before first live trade (2026-11-05)
df = eq.loc[base:].join(spy, how="inner")
df["strategy_return"] = df.equity.pct_change(); df["spy_return"] = df.spy_close.pct_change()
df["strategy_cum_return"] = df.equity / df.equity.iloc[0] - 1; df["spy_cum_return"] = df.spy_close / df.spy_close.iloc[0] - 1
df["strategy_drawdown"] = df.equity / df.equity.cummax() - 1; df["spy_drawdown"] = df.spy_close / df.spy_close.cummax() - 1
df["strategy_norm"] = 100 * (1 + df.strategy_cum_return); df["spy_norm"] = 100 * (1 + df.spy_cum_return)
out = df[["equity","strategy_return","strategy_cum_return","strategy_drawdown","spy_close","spy_return","spy_cum_return","spy_drawdown","strategy_norm","spy_norm"]].round(6)
out.to_csv(OUT + "equity_daily.csv", date_format="%Y-%m-%d")

def m(r, level):
    r = r.dropna(); dn = np.sqrt((np.minimum(r, 0) ** 2).mean())
    y = np.log(level.values); x = np.arange(len(y)); R2 = np.corrcoef(x, y)[0, 1] ** 2
    return {"total_return": level.iloc[-1] / level.iloc[0] - 1, "ann_vol": r.std() * np.sqrt(252),
            "sharpe": r.mean() / r.std() * np.sqrt(252), "sortino": r.mean() / dn * np.sqrt(252),
            "max_drawdown": (level / level.cummax() - 1).min(), "daily_std": r.std(), "pct_up_days": (r > 0).mean(),
            "best_day": r.max(), "worst_day": r.min(), "stability_r2": R2, "n_days": len(r)}
ms, mb = m(df.strategy_return, df.equity), m(df.spy_return, df.spy_close)
act = (df.strategy_return - df.spy_return).dropna()
extra = {"first_date": str(df.index[1].date()), "last_date": str(df.index[-1].date()), "start_equity": df.equity.iloc[0],
         "end_equity": df.equity.iloc[-1], "excess_return": ms["total_return"] - mb["total_return"],
         "beta": np.cov(df.strategy_return.dropna(), df.spy_return.dropna())[0,1] / df.spy_return.var(),
         "corr": df.strategy_return.corr(df.spy_return), "tracking_error_ann": act.std()*np.sqrt(252)}
json.dump({"strategy": ms, "spy": mb, **extra}, open(OUT + "metrics.json", "w"), indent=1, default=float)
print(json.dumps({"strategy": ms, "spy": mb, **extra}, indent=1, default=float))

# trade log
fills = json.load(open(RAW + "fills.json")); orders = json.load(open(RAW + "orders.json"))
fby = {}
for f in fills: fby.setdefault(f["order_id"], []).append(f)
rows = []
for o in orders:
    fs = fby.get(o["id"], [])
    q = float(o["filled_qty"]); px = float(o["filled_avg_price"])
    rows.append({"order_id": o["id"], "submitted_at_utc": o["submitted_at"], "filled_at_utc": o["filled_at"],
                 "fill_date_ny": pd.Timestamp(o["filled_at"]).tz_convert("America/New_York").date().isoformat(),
                 "symbol": o["symbol"], "side": o["side"], "type": o["type"], "time_in_force": o["time_in_force"],
                 "filled_qty": round(q, 9), "filled_avg_price": round(px, 6), "notional_usd": round(q * px, 2),
                 "n_fills": len(fs), "status": o["status"]})
tl = pd.DataFrame(rows).sort_values(["filled_at_utc", "symbol"]); tl.to_csv(OUT + "trade_log.csv", index=False)
print(len(tl), "orders,", len(fills), "fill records; sides", tl.side.value_counts().to_dict(), "turnover", tl.notional_usd.sum())
print(tl.groupby("fill_date_ny").notional_usd.sum())

# chart
fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 6.5), sharex=True, gridspec_kw={"height_ratios": [3, 1.2]})
a1.plot(df.index, df.strategy_norm, lw=2, color="#1f5fbf", label=f"Trend Core-Satellite ({ms['total_return']:+.2%})")
a1.plot(df.index, df.spy_norm, lw=1.6, color="#9a9a9a", label=f"SPY ({mb['total_return']:+.2%})")
a1.axhline(100, color="k", lw=0.6, ls=":"); a1.set_ylabel("Growth of 100"); a1.legend(loc="lower left", frameon=False)
a1.set_title(f"Alpaca Paper live record, {extra['first_date']} to {extra['last_date']} ({ms['n_days']} trading days), base = close {base.date()}")
a1.grid(alpha=0.3)
a2.fill_between(df.index, 100 * df.strategy_drawdown, 0, color="#1f5fbf", alpha=0.35, label=f"Strategy MDD {ms['max_drawdown']:.2%}")
a2.plot(df.index, 100 * df.spy_drawdown, color="#9a9a9a", lw=1.2, label=f"SPY MDD {mb['max_drawdown']:.2%}")
a2.set_ylabel("Drawdown %"); a2.legend(loc="lower left", frameon=False, fontsize=8); a2.grid(alpha=0.3)
fig.autofmt_xdate(); fig.tight_layout(); fig.savefig(OUT + "equity_curve.png", dpi=140)
