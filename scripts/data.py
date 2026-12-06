"""Daily close data from Yahoo Finance (Alpaca paper accounts only get IEX data)."""
import pandas as pd
import yfinance as yf


def load_prices(symbols, start="2005-01-01", end=None) -> pd.DataFrame:
    df = yf.download(sorted(set(symbols)), start=start, end=end, auto_adjust=True, progress=False, threads=False)["Close"]
    if isinstance(df, pd.Series):
        df = df.to_frame(symbols[0])
    df = df.dropna(how="all")
    missing = [s for s in symbols if s not in df.columns or df[s].dropna().empty]
    if missing:
        raise RuntimeError(f"missing price data for {missing}")
    if len(df) < 210:
        raise RuntimeError(f"price history too short: {len(df)} rows")
    return df
