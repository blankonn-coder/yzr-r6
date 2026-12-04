"""Jalankan semua skema di config.SCHEMES. Dipanggil dari workflow: python run.py"""
import importlib
import os
import sys
import traceback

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
    gagal = []
    # argumen opsional: python run.py historikal_entry  (kosong = semua skema di SCHEMES)
    for nama in (sys.argv[1:] or SCHEMES):
        # tiap skema berjalan sendiri: error di satu skema tidak menghentikan skema lain
        try:
            skema = importlib.import_module(nama)
            for msg in skema.run(data, url):
                print(msg)
        except Exception:
            print(f"[ERROR] skema {nama} gagal:")
            traceback.print_exc()
            gagal.append(nama)
    if gagal:
        print("Skema gagal:", ", ".join(gagal))
        sys.exit(1)


if __name__ == "__main__":
    main()
