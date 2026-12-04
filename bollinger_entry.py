"""Skema Bollinger Entry (filter): pantulan dan tembus tengah Bollinger Band di 1D, 4H, dan 1H.

Entry dibuka jika minimal dua timeframe berbeda memberi konfirmasi dengan arah yang sama:
- Pantulan BUY: low candle menyentuh batas bawah, lalu close kembali di dalam band dan tetap di dalam
  band sampai candle terakhir. Sentuhan terjadi 2 sampai 5 candle tertutup sebelum candle terakhir.
- Tembus tengah BUY: close candle terakhir di atas garis tengah, candle sebelumnya di bawah atau sama.
- SELL kebalikannya dengan batas atas.
Setiap timeframe memberi paling banyak satu konfirmasi. Dua arah sekaligus = batal.
Entry dicatat pada close candle 1 jam terakhir yang sudah tutup.

SL dan TP memakai high/low mingguan (Senin sampai Jumat minggu sebelumnya, data 1 jam), dikurangi
atau ditambah 3 pip. OS/OB hanya informasi.

Evaluasi: profit 10 pip dikunci begitu harga sudah searah sejauh itu. Jika SL kena lebih dulu,
hasilnya rugi sebesar jarak SL. Batas evaluasi 6 jam atau 24 candle 1 jam; jika belum tercapai,
hasil dihitung dari close candle 1 jam terakhir. Tidak ada pesan pemantauan.

Pengaturan ada di config.py (bagian Bollinger Entry).
"""
import json
import os
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import requests

from config_bollinger import (
    BB_PERIOD, BB_STD, BBS_ARSIP, BBS_MAKS_CEK, BBS_MAKS_JAM, BBS_PANTUL_MAKS, BBS_PANTUL_MIN,
    BBS_REPORT, BBS_SL_BUFFER, BBS_SL_MAKS, BBS_SL_MIN, BBS_STATE, BBS_TARGET_PIP,
    BBS_DILEWATI, VERSI_KODE,
    OB_Q, OS_Q, OSC_HIST, PAIRS,
)

TF = ("1D", "4H", "1H")
AGG = {"open": "first", "high": "max", "low": "min", "close": "last"}
MIN_BAR = BB_PERIOD + BBS_PANTUL_MAKS + 2


def _pip(pair):
    return 0.01 if "JPY" in pair else 0.0001


def _desimal(pair):
    return 3 if "JPY" in pair else 5


def _utc(h):
    if h.index.tz is None:
        h = h.copy()
        h.index = h.index.tz_localize("UTC")
    return h


def _h1(h, now_ts):
    """Candle 1 jam yang sudah tutup. Candle yang sedang berjalan dibuang."""
    h = h[["open", "high", "low", "close"]]
    return h[h.index + pd.Timedelta(hours=1) <= now_ts]


def _candle(h, now_ts):
    """Candle 1H, 4H, dan 1D yang sudah tutup. None jika data terlalu sedikit."""
    h1 = _h1(_utc(h), now_ts)
    if len(h1) < MIN_BAR:
        return None
    akhir = h1.index[-1] + pd.Timedelta(hours=1)
    out = {"1H": h1}
    for nama, rule, durasi in (("4H", "4h", pd.Timedelta(hours=4)), ("1D", "1D", pd.Timedelta(days=1))):
        r = h1.resample(rule).agg(AGG).dropna()
        out[nama] = r[r.index + durasi <= akhir]
    return out


def _bb(c):
    mid = c.close.rolling(BB_PERIOD).mean()
    sd = c.close.rolling(BB_PERIOD).std()
    return mid, mid + BB_STD * sd, mid - BB_STD * sd


def _pantul(c, arah):
    if len(c) < MIN_BAR:
        return False
    _, up, lo = _bb(c)
    last = len(c) - 1
    for usia in range(BBS_PANTUL_MIN, BBS_PANTUL_MAKS + 1):
        t = last - usia
        if arah == "BUY":
            if not c.low.iloc[t] <= lo.iloc[t]:
                continue
            ok = all(c.close.iloc[k] > lo.iloc[k] for k in range(t + 1, last + 1))
        else:
            if not c.high.iloc[t] >= up.iloc[t]:
                continue
            ok = all(c.close.iloc[k] < up.iloc[k] for k in range(t + 1, last + 1))
        if ok:
            return True
    return False


def _tembus(c, arah):
    mid, _, _ = _bb(c)
    if len(c) < 2 or np.isnan(mid.iloc[-1]) or np.isnan(mid.iloc[-2]):
        return False
    m1, m0 = mid.iloc[-1], mid.iloc[-2]
    now_c, prev_c = c.close.iloc[-1], c.close.iloc[-2]
    if arah == "BUY":
        return now_c > m1 and prev_c <= m0
    return now_c < m1 and prev_c >= m0


def _sinyal(c):
    """{arah: {tf: 'pantul'|'tembus'}} untuk arah yang punya minimal 2 timeframe. Dua arah = {}."""
    hasil = {}
    for arah in ("BUY", "SELL"):
        k = {}
        for tf in TF:
            if len(c[tf]) < MIN_BAR:
                continue
            if _pantul(c[tf], arah):
                k[tf] = "pantul"
            elif _tembus(c[tf], arah):
                k[tf] = "tembus"
        if len(k) >= 2:
            hasil[arah] = k
    return {} if len(hasil) == 2 else hasil


def _level_mingguan(h1):
    """(support, resisten) = low dan high Senin sampai Jumat minggu sebelumnya."""
    t = h1.index[-1]
    if t.weekday() >= 5:
        senin = (t + pd.Timedelta(days=7 - t.weekday())).normalize()
    else:
        senin = (t - pd.Timedelta(days=t.weekday())).normalize()
    awal = senin - pd.Timedelta(days=7)
    seg = h1[(h1.index >= awal) & (h1.index < awal + pd.Timedelta(days=5))]
    if seg.empty:
        return None
    return float(seg.low.min()), float(seg.high.max())


def _rencana(pair, arah, entry, sup, res):
    """SL dan TP dari level mingguan, ditambah/dikurangi buffer. valid = urutan harga benar."""
    pip, d = _pip(pair), _desimal(pair)
    if arah == "BUY":
        sl = sup - BBS_SL_BUFFER * pip
        tp = res - BBS_SL_BUFFER * pip
        valid = sl < entry < tp
        sl_pip = (entry - sl) / pip
    else:
        sl = res + BBS_SL_BUFFER * pip
        tp = sup + BBS_SL_BUFFER * pip
        valid = tp < entry < sl
        sl_pip = (sl - entry) / pip
    return round(sl, d), round(tp, d), round(sl_pip, 1), valid


def _label(c, arah):
    """Informasi OS/OB dari stochastic 14 (sama dengan skema historikal_entry)."""
    ll, hh = c.low.rolling(14).min(), c.high.rolling(14).max()
    k = ((c.close - ll) / (hh - ll) * 100).rolling(3).mean()
    prev = k.shift(1)
    os_ = k.iloc[-1] < prev.rolling(OSC_HIST, min_periods=100).quantile(OS_Q).iloc[-1]
    ob_ = k.iloc[-1] > prev.rolling(OSC_HIST, min_periods=100).quantile(OB_Q).iloc[-1]
    if (arah == "BUY" and ob_) or (arah == "SELL" and os_):
        return "berlawanan OS/OB"
    if (arah == "BUY" and os_) or (arah == "SELL" and ob_):
        return "searah OS/OB"
    return "netral"


def _bb_info(c, pair):
    """Posisi harga (0 = batas bawah, 1 = batas atas) dan lebar band per timeframe, untuk arsip."""
    pip = _pip(pair)
    out = {}
    for tf in TF:
        if len(c[tf]) < BB_PERIOD:
            continue
        _, up, lo = _bb(c[tf])
        rentang = up.iloc[-1] - lo.iloc[-1]
        if np.isnan(rentang) or rentang <= 0:
            continue
        out[tf] = {"posisi": round((c[tf].close.iloc[-1] - lo.iloc[-1]) / rentang, 2),
                   "lebar_pip": round(rentang / pip, 1)}
    return out


def _teks_konf(k):
    return ", ".join(f"{tf} {j}" for tf, j in k.items())


def _muat(path=BBS_STATE):
    if not os.path.exists(path):
        return {"aktif": [], "kondisi": {}}
    with open(path, encoding="utf-8") as f:
        s = json.load(f)
    s.setdefault("aktif", [])
    s.setdefault("kondisi", {})
    return s


def _simpan(state, path=BBS_STATE):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=1)


def _arsip(records, path=BBS_ARSIP):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:   # selalu dibuat, agar git add tidak gagal
        for r in records:
            r = {**r, "versi": VERSI_KODE}
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def _arsip_dilewati(records, path=BBS_DILEWATI):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    kunci = set()   # satu sinyal (bar, pair, arah) hanya dicatat sekali walau run diulang
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for l in f:
                if l.strip():
                    r0 = json.loads(l)
                    kunci.add((r0.get("waktu"), r0.get("pair"), r0.get("arah")))
    with open(path, "a", encoding="utf-8") as f:
        for r in records:
            k = (r.get("waktu"), r.get("pair"), r.get("arah"))
            if k in kunci:
                continue
            kunci.add(k)
            r = {**r, "versi": VERSI_KODE}
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def _cek(state, data, now, now_ts):
    """Evaluasi entry aktif dengan candle 1 jam baru. Return (state, selesai)."""
    masih, selesai = [], []
    for w in state["aktif"]:
        pair, buy = w["pair"], w["arah"] == "BUY"
        pip, d = _pip(pair), _desimal(pair)
        tgt = round(w["entry"] + BBS_TARGET_PIP * pip if buy else w["entry"] - BBS_TARGET_PIP * pip, d)
        hasil = harga = None
        h = data.get(pair)
        if h is not None:
            h1 = _h1(_utc(h), now_ts)
            for ts, bar in h1[h1.index > pd.Timestamp(w["bar_terakhir"])].iterrows():
                if w["cek"] >= BBS_MAKS_CEK:
                    break
                w["cek"] += 1
                w["bar_terakhir"] = str(ts)
                w["harga_terakhir"] = round(float(bar.close), d)
                # Jika SL dan target kena di candle yang sama, SL dihitung lebih dulu (konservatif).
                if (bar.low <= w["sl"]) if buy else (bar.high >= w["sl"]):
                    hasil, harga = "SL kena", w["sl"]
                    break
                if (bar.high >= tgt) if buy else (bar.low <= tgt):
                    hasil, harga = "TP kena", tgt
                    break
        habis_waktu = now - datetime.fromisoformat(w["mulai"]) >= timedelta(hours=BBS_MAKS_JAM)
        if hasil is None and (habis_waktu or w["cek"] >= BBS_MAKS_CEK):
            hasil = "selesai 6 jam" if habis_waktu else "selesai 24 cek"
            harga = w["harga_terakhir"]
        if hasil is None:
            masih.append(w)
            continue
        if hasil == "SL kena":
            pip_hasil = -w["sl_pip"]
        elif hasil == "TP kena":
            pip_hasil = float(BBS_TARGET_PIP)
        else:
            pip_hasil = round((harga - w["entry"]) / pip * (1 if buy else -1), 1)
        selesai.append({
            "pair": pair, "arah": w["arah"], "waktu_sinyal": w["bar_sinyal"],
            "entry": w["entry"], "sl": w["sl"], "tp_mingguan": w["tp_mingguan"], "sl_pip": w["sl_pip"],
            "level_mingguan": w["level_mingguan"], "konfirmasi": w["konfirmasi"], "bb": w["bb"],
            "label": w["label"], "mulai": w["mulai"], "selesai": now.isoformat(), "cek": w["cek"],
            "hasil": hasil, "harga_keluar": harga, "pip": pip_hasil,
        })
    state["aktif"] = masih
    return state, selesai


def _tulis(baris, aktif, now, path=BBS_REPORT):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    L = [f"# Bollinger Entry (filter), {now:%Y-%m-%d %H:%M} UTC", "",
         "Level mingguan: high/low Senin sampai Jumat minggu sebelumnya, dari data 1 jam.", "",
         "## Kondisi saat ini", "",
         "| Pair | Waktu (1H tutup) | Harga | Support mingguan | Resisten mingguan | Sinyal | Status |",
         "|---|---|---|---|---|---|---|"]
    for r in baris:
        if "harga" not in r:
            L.append(f"| {r['pair']} | | | | | | {r['status']} |")
        else:
            L.append(f"| {r['pair']} | {r['waktu']} | {r['harga']} | {r.get('sup', '-')} | "
                     f"{r.get('res', '-')} | {r['sinyal']} | {r['status']} |")
    L += ["", "## Entry aktif", ""]
    if aktif:
        L += ["| Pair | Arah | Entry | SL | TP mingguan | Konfirmasi | Mulai | Cek |",
              "|---|---|---|---|---|---|---|---|"]
        for w in aktif:
            L.append(f"| {w['pair']} | {w['arah']} | {w['entry']} | {w['sl']} | {w['tp_mingguan']} | "
                     f"{_teks_konf(w['konfirmasi'])} | {w['mulai'][:16]} | {w['cek']} |")
    else:
        L.append("Tidak ada.")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


def _kirim(url, baru, selesai):
    embeds = []
    if baru:
        embeds.append({"title": f"Bollinger entry baru ({len(baru)})", "color": 5793266,
                       "fields": [{"name": f"{w['pair']} {w['arah']} @ {w['entry']}",
                                   "value": (f"SL {w['sl']} ({w['sl_pip']} pip) · TP mingguan {w['tp_mingguan']}\n"
                                             f"konfirmasi: {_teks_konf(w['konfirmasi'])}\nlabel: {w['label']}"),
                                   "inline": False} for w in baru][:25]})
    if selesai:
        embeds.append({"title": f"Hasil Bollinger entry ({len(selesai)})", "color": 5793266,
                       "fields": [{"name": f"{r['pair']} {r['arah']}",
                                   "value": f"{r['hasil']} · {r['pip']} pip",
                                   "inline": False} for r in selesai][:25]})
    if not embeds:
        return "Bollinger: tidak ada entry atau hasil baru"
    if not url:
        return "Bollinger: URL Discord kosong, dilewati"
    try:
        r = requests.post(url, json={"embeds": embeds}, timeout=15)
        return f"Bollinger Discord: HTTP {r.status_code}"
    except requests.RequestException as e:
        return f"Bollinger Discord: gagal kirim ({type(e).__name__})"


def run(data, url, now=None):
    """Satu run skema. data: dict pair -> DataFrame 1 jam. Return daftar pesan untuk ditampilkan."""
    now = now or datetime.now(timezone.utc)
    now_ts = pd.Timestamp(now)
    state = _muat()
    kondisi = state["kondisi"]
    state, selesai = _cek(state, data, now, now_ts)
    aktif_key = {(w["pair"], w["arah"]) for w in state["aktif"]}
    baru, baris, dilewati = [], [], []

    for pair in PAIRS:
        h = data.get(pair)
        if h is None:
            baris.append({"pair": pair, "status": "file tidak ada"})
            continue
        c = _candle(h, now_ts)
        if c is None:
            baris.append({"pair": pair, "status": "data tidak cukup"})
            continue
        h1 = c["1H"]
        d = _desimal(pair)
        harga = float(h1.close.iloc[-1])
        waktu = h1.index[-1]
        lev = _level_mingguan(h1)
        sinyal = _sinyal(c)
        status = []

        for arah in ("BUY", "SELL"):
            key = f"{pair}|{arah}"
            if arah not in sinyal:
                kondisi[key] = False
                continue
            if kondisi.get(key) or (pair, arah) in aktif_key:
                kondisi[key] = True   # sinyal yang sama tidak boleh membuka entry lagi setelah entry aktif selesai
                status.append(f"{arah} sudah aktif")
                continue
            if lev is None:
                status.append(f"{arah} level mingguan tidak ada")
                dilewati.append({"waktu": str(waktu), "pair": pair, "arah": arah, "alasan": "level mingguan tidak ada", "harga": round(harga, d)})
                continue
            sl, tp, sl_pip, valid = _rencana(pair, arah, harga, *lev)
            if not valid:
                status.append(f"{arah} dilewati (harga tidak berada di antara level mingguan)")
                dilewati.append({"waktu": str(waktu), "pair": pair, "arah": arah, "alasan": "harga tidak berada di antara level mingguan", "harga": round(harga, d), "sl_pip": sl_pip})
                continue
            if not (BBS_SL_MIN <= sl_pip <= BBS_SL_MAKS):
                status.append(f"{arah} dilewati (SL {sl_pip} pip di luar {BBS_SL_MIN}-{BBS_SL_MAKS})")
                dilewati.append({"waktu": str(waktu), "pair": pair, "arah": arah, "alasan": f"SL {sl_pip} pip di luar {BBS_SL_MIN}-{BBS_SL_MAKS}", "harga": round(harga, d), "sl_pip": sl_pip})
                continue
            w = {
                "pair": pair, "arah": arah, "entry": round(harga, d), "sl": sl,
                "tp_mingguan": tp, "sl_pip": sl_pip,
                "level_mingguan": [round(lev[0], d), round(lev[1], d)],
                "konfirmasi": sinyal[arah], "bb": _bb_info(c, pair), "label": _label(h1, arah),
                "bar_sinyal": str(waktu), "bar_terakhir": str(waktu), "harga_terakhir": round(harga, d),
                "mulai": now.isoformat(), "cek": 0,
            }
            state["aktif"].append(w)
            aktif_key.add((pair, arah))
            baru.append(w)
            kondisi[key] = True
            status.append(f"{arah} entry dibuka")

        row = {"pair": pair, "waktu": str(waktu), "harga": round(harga, d),
               "sinyal": "; ".join(f"{a}: {_teks_konf(k)}" for a, k in sinyal.items()) or "-",
               "status": "; ".join(status) or "menunggu"}
        if lev:
            row["sup"], row["res"] = round(lev[0], d), round(lev[1], d)
        baris.append(row)

    _simpan(state)
    _arsip(selesai)
    _arsip_dilewati(dilewati)
    _tulis(baris, state["aktif"], now)
    msg = _kirim(url, baru, selesai)
    return [msg, f"Bollinger entry: {len(baru)} baru, {len(selesai)} selesai, {len(state['aktif'])} aktif"]
