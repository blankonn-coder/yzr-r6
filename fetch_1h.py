"""Ambil data 1 jam dari Yahoo untuk semua pair di config.PAIRS.
Hasil: <DATA_DIR>/<PAIR>_1h.csv dengan kolom time,open,high,low,close.

- Jika file pair sudah ada (dipulihkan dari cache), hanya 7 hari terakhir diambil lalu digabung.
  Bar terakhir yang sebelumnya belum tutup ikut diganti dengan data terbaru.
- Jika belum ada, diambil 730 hari penuh.
Tiap pair dicoba sampai 3 kali. Program gagal hanya jika tidak ada satu pun pair berhasil."""
import os
import sys
import time
from datetime import datetime, timezone

import pandas as pd
import yfinance as yf

from config import DATA_DIR, PAIRS

COBA = 3
ARSIP_BAR = "database/bars"   # arsip bar per bulan, hanya bulan yang sudah lengkap
PERIODE_PENUH = "730d"
PERIODE_TAMBAH = "7d"


def ambil(p, periode):
    """Return DataFrame, atau None jika gagal setelah semua percobaan."""
    for i in range(1, COBA + 1):
        try:
            t = yf.download(p + "=X", period=periode, interval="1h",
                            progress=False, auto_adjust=False)
            if t is not None and not t.empty:
                return t
            print(f"{p}: percobaan {i} kosong")
        except Exception as e:
            print(f"{p}: percobaan {i} error: {e}")
        if i < COBA:
            time.sleep(5 * i)
    return None


def bersihkan(t):
    t.columns = [c[0].lower() if isinstance(c, tuple) else c.lower() for c in t.columns]
    t = t[["open", "high", "low", "close"]].dropna()
    t.index = pd.to_datetime(t.index, utc=True)
    t.index.name = "time"
    return t


def arsipkan_bulanan(p, df, sekarang):
    """Tulis bar satu pair per bulan ke database/bars/<YYYY-MM>/<PAIR>_1h.csv.gz.
    Hanya bulan yang sudah lewat dan datanya mulai dari awal bulan (tidak terpotong).
    File yang sudah ada tidak ditulis ulang."""
    idx = df.index.tz_convert(None)
    bulan_ini = pd.Timestamp(sekarang).tz_convert(None).to_period("M")
    for per in sorted(set(idx.to_period("M"))):
        if per >= bulan_ini:
            continue
        sub = df[idx.to_period("M") == per]
        if sub.index.min().tz_convert(None) > per.start_time + pd.Timedelta(days=3):
            continue
        path = f"{ARSIP_BAR}/{per}/{p}_1h.csv.gz"
        if os.path.exists(path):
            continue
        os.makedirs(os.path.dirname(path), exist_ok=True)
        sub.to_csv(path, compression="gzip")


def main():
    os.makedirs(DATA_DIR, exist_ok=True)
    gagal, berhasil = [], 0
    for p in PAIRS:
        f = f"{DATA_DIR}/{p}_1h.csv"
        lama = None
        if os.path.exists(f):
            lama = pd.read_csv(f, parse_dates=["time"], index_col="time")
            lama.index = pd.to_datetime(lama.index, utc=True)
        # pakai mode tambahan hanya jika data lama masih menyambung (tidak ada celah > 5 hari)
        sambung = lama is not None and (
            pd.Timestamp(datetime.now(timezone.utc)) - lama.index.max() <= pd.Timedelta(days=5))
        t = ambil(p, PERIODE_TAMBAH if sambung else PERIODE_PENUH)
        if t is None:
            if lama is not None:
                # data lama masih dipakai, hanya tidak diperbarui pada run ini
                print(f"{p}: gagal diperbarui, memakai data lama")
                berhasil += 1
            else:
                gagal.append(p)
            continue
        baru = bersihkan(t)
        gabung = baru if not sambung else pd.concat([lama, baru])
        gabung = gabung[~gabung.index.duplicated(keep="last")].sort_index()
        gabung.to_csv(f)
        if os.environ.get("ARSIP_BULANAN") == "1":   # hanya job historikal yang menulis arsip bar
            arsipkan_bulanan(p, gabung, datetime.now(timezone.utc))
        berhasil += 1
        print(p, len(gabung), gabung.index.max())
    if gagal:
        print("PERINGATAN: pair gagal diambil:", ", ".join(gagal))
    if berhasil == 0:
        print("GAGAL: tidak ada data yang berhasil diambil")
        sys.exit(1)


if __name__ == "__main__":
    main()
