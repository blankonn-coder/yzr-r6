"""Ambil data 1 jam (730 hari) dari Yahoo untuk semua pair di config.PAIRS.
Hasil: <DATA_DIR>/<PAIR>_1h.csv dengan kolom time,open,high,low,close."""
import os

import pandas as pd
import yfinance as yf

from config import DATA_DIR, PAIRS


def main():
    os.makedirs(DATA_DIR, exist_ok=True)
    for p in PAIRS:
        t = yf.download(p + "=X", period="730d", interval="1h",
                        progress=False, auto_adjust=False)
        if t is None or t.empty:
            print(p, "kosong, dilewati")
            continue
        t.columns = [c[0].lower() if isinstance(c, tuple) else c.lower() for c in t.columns]
        t = t[["open", "high", "low", "close"]].dropna()
        t.index = pd.to_datetime(t.index, utc=True)
        t.index.name = "time"
        t.to_csv(f"{DATA_DIR}/{p}_1h.csv")
        print(p, len(t), t.index.max())


if __name__ == "__main__":
    main()
