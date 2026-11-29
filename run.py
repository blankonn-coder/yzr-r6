"""Jalankan semua skema di config.SCHEMES. Dipanggil dari workflow: python run.py"""
import importlib
import os

import pandas as pd

from config import DATA_DIR, PAIRS, SCHEMES


def muat(pair):
    """Baca data 1 jam satu pair. None jika file tidak ada."""
    f = os.path.join(DATA_DIR, f"{pair}_1h.csv")
    if not os.path.exists(f):
        return None
    h = pd.read_csv(f, parse_dates=["time"], index_col="time").sort_index()
    h = h[~h.index.duplicated()].dropna()
    h["date"] = h.index.floor("D")
    return h


def main():
    url = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    data = {}
    for p in PAIRS:
        h = muat(p)
        if h is not None:
            data[p] = h
    for nama in SCHEMES:
        skema = importlib.import_module(nama)
        for msg in skema.run(data, url):
            print(msg)


if __name__ == "__main__":
    main()
