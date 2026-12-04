"""Skema Historikal Entry 1 jam.

Analisa sentuhan level kemarin, tulis laporan, kirim notifikasi ke Discord, dan pantau hasilnya.
Bot tidak membuka entry otomatis. Aturan (belum tervalidasi di luar sampel, hanya untuk dianalisa manual):
- Menyentuh support kemarin: tren kuat -> SELL, tren lemah -> BUY
- Menyentuh resisten kemarin: tren kuat -> BUY, tren lemah -> SELL
- Label OS/OB: searah / berlawanan / netral (berlawanan tetap ditampilkan)
- SL di sisi level kemarin. TP baseline dan TP ke level berlawanan sebagai info.

Pengaturan ada di config.py.
"""
import json
import os
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import requests

from config_historikal import (
    BB_PERIOD, BB_STD, ER_HIST, ER_Q, ER_WIN, MAKS_CEK, MAKS_JAM, HE_COOLDOWN_JAM, OB_Q, OSC_HIST, OS_Q,
    PAIRS, PIP_TOUCH, SL_MAX, SL_MIN, TERCATAT_SIMPAN_JAM, TP_BASE, HE_TP_PEMANTAUAN,
    HE_ARSIP, HE_REPORT, HE_STATE, HE_MAKS_PER_LEVEL, HE_HANYA_SEARAH, HE_LEWATI,
    VERSI_KODE, HE_DILEWATI,
)

STATE = HE_STATE
ARSIP = HE_ARSIP


def analisa(pair, h):
    pip = 0.01 if "JPY" in pair else 0.0001
    g = h.groupby("date")
    dd = pd.DataFrame({"hi": g.high.max(), "lo": g.low.min(), "n": g.size()})
    dd["hi_k"], dd["lo_k"] = dd.hi.shift(1), dd.lo.shift(1)     # level = high/low hari sebelumnya; hari ini tidak dipakai
    h = h.join(dd[["hi_k","lo_k"]], on="date")
    last = h.iloc[-1]
    hi_k, lo_k = last.hi_k, last.lo_k
    if np.isnan(hi_k) or np.isnan(lo_k):
        return None
    er = (h.close - h.close.shift(ER_WIN)).abs() / h.close.diff().abs().rolling(ER_WIN).sum()
    strong = er.iloc[-1] > er.shift(1).rolling(ER_HIST, min_periods=300).quantile(ER_Q).iloc[-1]
    ll, hh = h.low.rolling(14).min(), h.high.rolling(14).max()
    k = ((h.close-ll)/(hh-ll)*100).rolling(3).mean()
    os_ = k.iloc[-1] < k.shift(1).rolling(OSC_HIST, min_periods=100).quantile(OS_Q).iloc[-1]
    ob_ = k.iloc[-1] > k.shift(1).rolling(OSC_HIST, min_periods=100).quantile(OB_Q).iloc[-1]
    mid = h.close.rolling(BB_PERIOD).mean()
    sd = h.close.rolling(BB_PERIOD).std()
    bb_up, bb_lo = mid + BB_STD*sd, mid - BB_STD*sd
    rentang = bb_up.iloc[-1] - bb_lo.iloc[-1]
    bb_pos = (last.close - bb_lo.iloc[-1]) / rentang if rentang > 0 else np.nan   # %B: 0 = band bawah, 1 = band atas
    bb_lebar = rentang / pip
    t = PIP_TOUCH * pip
    sup = (last.low <= lo_k+t) and (last.high >= lo_k-t)
    res = (last.high >= hi_k-t) and (last.low <= hi_k+t)
    if sup == res:                       # tidak menyentuh, atau keduanya (kisaran terlalu sempit)
        return dict(pair=pair, status="tidak ada sentuhan" if not sup else "menyentuh kedua level", waktu=h.index[-1])
    tipe = "support" if sup else "resisten"
    tren = "kuat" if strong else "lemah"
    if sup:
        arah = "SELL" if strong else "BUY"
    else:
        arah = "BUY" if strong else "SELL"
    sl_pip = float(np.clip(((last.close-lo_k) if arah=="BUY" else (hi_k-last.close))/pip, SL_MIN, SL_MAX))
    tp_lawan = float(np.clip((hi_k-last.close)/pip if arah=="BUY" else (last.close-lo_k)/pip, 10, 60))
    if (arah=="BUY" and ob_) or (arah=="SELL" and os_):
        label = "BERLAWANAN OS/OB (historikal entry)"
    elif (arah=="BUY" and os_) or (arah=="SELL" and ob_):
        label = "searah OS/OB"
    else:
        label = "netral"
    if (tipe, arah) in HE_LEWATI:
        return dict(pair=pair, status=f"dilewati: {tipe} {arah} (aturan dinonaktifkan)",
                    waktu=h.index[-1], arah=arah, label=label, tipe=tipe, tren=tren)
    if HE_HANYA_SEARAH and label != "searah OS/OB":
        return dict(pair=pair, status=f"dilewati: label {label}, arah {arah}, tren {tren}",
                    waktu=h.index[-1], arah=arah, label=label, tipe=tipe, tren=tren)
    return dict(pair=pair, status="SENTUH", waktu=h.index[-1], harga=round(last.close,5),
                tipe=tipe, tren=tren, arah=arah, label=label,
                sl_pip=round(sl_pip,1), tp_base=TP_BASE, tp_lawan=round(tp_lawan,1),
                sl_level=round(lo_k if arah=="BUY" else hi_k,5), lvl=round(lo_k if sup else hi_k,5),
                bb_pos=None if np.isnan(bb_pos) else round(float(bb_pos),2),
                bb_lebar=None if np.isnan(bb_lebar) else round(float(bb_lebar),1))

def tulis(hasil, out):
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    L = ["# Historikal Entry 1 jam (belum tervalidasi, historikal entry)", ""]
    sent = [r for r in hasil if r.get("status")=="SENTUH"]
    if not sent:
        L.append("Tidak ada pair yang menyentuh level kemarin pada jam terakhir.")
    else:
        L += ["| Pair | Waktu (UTC) | Harga | Level | Tipe | Tren | Arah | Label | SL (pip) | TP baseline | TP ke level lawan |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
        for r in sent:
            L.append(f"| {r['pair']} | {r['waktu']} | {r['harga']} | {r['lvl']} | {r['tipe']} | {r['tren']} | {r['arah']} | {r['label']} | {r['sl_pip']} | {r['tp_base']} | {r['tp_lawan']} |")
    L += ["", "Pair lain tidak menyentuh level kemarin:"]
    for r in hasil:
        if r.get("status")!="SENTUH":
            L.append(f"- {r['pair']}: {r.get('status','data tidak cukup')}")
    open(out,"w",encoding="utf-8").write("\n".join(L)+"\n")
    return "\n".join(L)



def kirim_discord(url, hasil):
    """Kirim historikal entry 1 jam sebagai embed terpisah, hanya jika ada pair yang menyentuh level. Tanpa DISCORD_WEBHOOK_URL: dilewati."""
    sent = [r for r in hasil if r.get("status") == "SENTUH"]
    if not url:
        return "Discord: tidak dikirim (DISCORD_WEBHOOK_URL kosong)"
    if not sent:
        return "Discord: tidak ada sentuhan, tidak dikirim"
    fields = [{
        "name": f"{r['pair']} · {r['tipe']} {r['lvl']} · {r['arah']}",
        "value": f"tren {r['tren']} · {r['label']}\nSL {r['sl_pip']} pip · TP {r['tp_base']} pip · TP lawan {r['tp_lawan']} pip",
        "inline": False,
    } for r in sent]
    embed = {
        "title": "🔔 HISTORIKAL ENTRY",
        "description": "Belum tervalidasi, historikal entry",
        "color": 5793266,
        "fields": fields[:25],
        "footer": {"text": "Pemantauan pergerakan pair"},
    }
    pertama = sent[0]
    sisa = f" dan {len(sent) - 1} pair lain" if len(sent) > 1 else ""
    notif = f"🔔 HISTORIKAL ENTRY · {pertama['pair']} {pertama['arah']} · {pertama['tipe']} {pertama['lvl']}{sisa}"
    try:
        r = requests.post(url, json={"content": notif, "embeds": [embed]}, timeout=15)
        return f"Discord: HTTP {r.status_code}"
    except requests.RequestException as e:
        return f"Discord: gagal kirim ({type(e).__name__})"
def _pip(pair):
    return 0.01 if "JPY" in pair else 0.0001


def _desimal(pair):
    return 3 if "JPY" in pair else 5


def _muat(path=STATE):
    if not os.path.exists(path):
        return {"aktif": [], "tercatat": []}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _simpan(state, path=STATE):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def _arsip(records, path=ARSIP):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:   # selalu dibuat, agar git add tidak gagal
        for r in records:
            r = {**r, "versi": VERSI_KODE}
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def _arsip_dilewati(records, path=HE_DILEWATI):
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


def _catat_dilewati(hasil, hasil_note):
    """Catat sinyal yang tidak diambil: gagal filter analisa, atau kena cooldown."""
    rec = []
    for r in hasil:
        st = str(r.get("status", ""))
        if st.startswith("dilewati"):
            alasan = st
        elif st == "SENTUH" and r not in hasil_note:
            alasan = "cooldown"
        else:
            continue
        rec.append({"waktu": str(r.get("waktu")), "pair": r.get("pair"), "arah": r.get("arah"),
                    "tipe": r.get("tipe"), "label": r.get("label"), "tren": r.get("tren"), "alasan": alasan})
    _arsip_dilewati(rec)


def buka(state, sent, now):
    """Catat pair yang baru menyentuh level. Dilewati jika pair+arah masih dipantau,
    atau bar sumbernya sudah pernah dicatat (mencegah alert ulang dari bar yang sama)."""
    aktif_keys = {(w["pair"], w["arah"]) for w in state["aktif"]}
    tercatat = {(t["pair"], t["arah"], t["bar"]) for t in state["tercatat"]}
    lvl_count = state.setdefault("lvl_count", {})
    for r in sent:
        key = (r["pair"], r["arah"])
        bar = str(r["waktu"])
        if key in aktif_keys or (r["pair"], r["arah"], bar) in tercatat:
            continue
        lk = f"{r['pair']}|{r['lvl']}"
        if r["pair"] in HE_MAKS_PER_LEVEL and lvl_count.get(lk, {}).get("n", 0) >= HE_MAKS_PER_LEVEL[r["pair"]]:
            continue
        pair, buy = r["pair"], r["arah"] == "BUY"
        pip, dec = _pip(pair), _desimal(pair)
        entry = float(r["harga"])
        sl = entry - pip * r["sl_pip"] if buy else entry + pip * r["sl_pip"]
        tp = entry + pip * HE_TP_PEMANTAUAN if buy else entry - pip * HE_TP_PEMANTAUAN
        state["aktif"].append({
            "pair": pair, "arah": r["arah"], "tipe": r["tipe"], "lvl": r["lvl"],
            "tren": r["tren"], "label": r["label"],
            "bb_pos": r.get("bb_pos"), "bb_lebar": r.get("bb_lebar"),
            "entry": round(entry, dec), "sl": round(sl, dec), "tp": round(tp, dec),
            "sl_pip": r["sl_pip"], "mulai": now.isoformat(), "cek": 0,
            "bar_sumber": bar, "bar_terakhir": bar, "harga_terakhir": round(entry, dec),
            "mfe": 0.0, "mae": 0.0,
        })
        aktif_keys.add(key)
        tercatat.add((pair, r["arah"], bar))
        lvl_count.setdefault(lk, {"n": 0, "dari": now.isoformat()})["n"] += 1
    state["tercatat"] = [{"pair": p, "arah": a, "bar": b} for p, a, b in tercatat
                         if pd.Timestamp(b) >= pd.Timestamp(now) - pd.Timedelta(hours=TERCATAT_SIMPAN_JAM)]
    state["lvl_count"] = {k: v for k, v in lvl_count.items()
                          if pd.Timestamp(v["dari"]) >= pd.Timestamp(now) - pd.Timedelta(hours=TERCATAT_SIMPAN_JAM)}
    return state


def _nilai_bar(w, bar):
    """Return (hasil, harga_keluar) jika SL atau TP kena di bar ini, selain itu (None, None)."""
    buy = w["arah"] == "BUY"
    sl_kena = bar.low <= w["sl"] if buy else bar.high >= w["sl"]
    tp_kena = bar.high >= w["tp"] if buy else bar.low <= w["tp"]
    if sl_kena:
        return "SL kena", w["sl"]
    if tp_kena:
        return "TP kena", w["tp"]
    return None, None


def cek(state, data, now):
    """Cek semua pemantauan aktif satu kali. Return (masih_aktif, selesai)."""
    masih, selesai = [], []
    for w in state["aktif"]:
        w["cek"] += 1
        hasil, harga = None, None
        h = data.get(w["pair"])
        if h is not None and len(h):
            pip = _pip(w["pair"])
            buy = w["arah"] == "BUY"
            # hanya bar yang sudah tutup (awal bar + 1 jam <= now) dan belum dinilai; bar yang sedang berjalan
            # tidak dinilai, agar tidak terkunci dengan harga sementara
            tutup = h.index + pd.Timedelta(hours=1) <= pd.Timestamp(now)
            baru = h[tutup & (h.index > pd.Timestamp(w["bar_terakhir"]))]
            for ts, bar in baru.iterrows():
                fav = (bar.high - w["entry"]) / pip if buy else (w["entry"] - bar.low) / pip
                adv = (w["entry"] - bar.low) / pip if buy else (bar.high - w["entry"]) / pip
                w["mfe"] = round(max(w["mfe"], fav), 1)
                w["mae"] = round(max(w["mae"], adv), 1)
                w["bar_terakhir"] = str(ts)
                w["harga_terakhir"] = round(float(bar.close), _desimal(w["pair"]))
                hasil, harga = _nilai_bar(w, bar)
                if hasil:
                    break

        habis_waktu = now - datetime.fromisoformat(w["mulai"]) >= timedelta(hours=MAKS_JAM)
        habis_cek = w["cek"] >= MAKS_CEK
        if hasil is None and (habis_waktu or habis_cek):
            hasil = "selesai 6 jam" if habis_waktu else "selesai 24 cek"
            harga = w["harga_terakhir"]

        if hasil is None:
            masih.append(w)
            continue

        pip = _pip(w["pair"])
        selisih = harga - w["entry"] if w["arah"] == "BUY" else w["entry"] - harga
        selesai.append({
            **w, "hasil": hasil, "harga_keluar": round(harga, _desimal(w["pair"])),
            "pip": round(selisih / pip, 1), "selesai": now.isoformat(),
        })
    state["aktif"] = masih
    return state, selesai


def _baris(r):
    return (f"**{r['pair']}** {r['arah']} · {r['hasil']}\n"
            f"> entry {r['entry']} · keluar {r['harga_keluar']} · pip {r['pip']:+}\n"
            f"> MFE {r['mfe']} / MAE {r['mae']} pip · {r['cek']} cek")


def _hasil_gaya(r):
    """Label, ikon, dan warna untuk satu hasil: PROFIT, RUGI, atau IMPAS."""
    pip = round(r["pip"], 1)
    if pip > 0:
        return "PROFIT", "✅", 5763719      # hijau
    if pip < 0:
        return "RUGI", "❌", 15548997       # merah
    return "IMPAS", "➖", 9807270           # abu-abu


def kirim(url, selesai, aktif):
    """Kirim hasil 6 jam: satu notifikasi dan satu embed per pair yang sudah selesai."""
    if not url:
        return "Pemantauan: tidak dikirim (webhook kosong)"
    if not selesai:
        return f"Pemantauan: tidak ada yang selesai, aktif {aktif}"
    terkirim = 0
    for r in selesai:
        label, ikon, warna = _hasil_gaya(r)
        pip = round(r["pip"], 1)
        pip_teks = f"{pip:+}"
        judul_hasil = "HASIL 6 JAM" if r["hasil"] == "selesai 6 jam" else f"HASIL {r['hasil'].upper()}"
        notif = f"{ikon} {label} {pip_teks} pip · {r['pair']} {r['arah']} · {r['hasil']}"
        embed = {
            "title": f"📊 {judul_hasil} · {label}",
            "description": (f"**{r['pair']}** · {r['arah']} · entry {r['entry']} · keluar {r['harga_keluar']}\n\n"
                            f"{label.capitalize()} {abs(pip)} pip"),
            "color": warna,
        }
        try:
            res = requests.post(url, json={"content": notif, "embeds": [embed]}, timeout=15)
            if res.status_code < 300:
                terkirim += 1
        except requests.RequestException:
            pass
    return f"Pemantauan Discord: {terkirim}/{len(selesai)} hasil terkirim, aktif {aktif}"


def kirim_pergerakan(url, aktif):
    """Kirim pergerakan semua pair yang sedang dipantau. Dipanggil setiap run, agar pemantauan terlihat di Discord."""
    if not url:
        return "Pergerakan: tidak dikirim (webhook kosong)"
    if not aktif:
        return "Pergerakan: tidak ada pair yang dipantau"
    fields = []
    for w in aktif:
        pip = _pip(w["pair"])
        buy = w["arah"] == "BUY"
        selisih = w["harga_terakhir"] - w["entry"] if buy else w["entry"] - w["harga_terakhir"]
        fields.append({
            "name": f"{w['pair']} · {w['arah']} · entry {w['entry']}",
            "value": f"harga {w['harga_terakhir']} · {round(selisih / pip, 1):+} pip",
            "inline": False,
        })
    embed = {
        "title": "Pergerakan pair historikal entry",
        "description": f"{len(aktif)} pair dipantau",
        "color": 5793266,
        "fields": fields[:25],
    }
    try:
        r = requests.post(url, json={"embeds": [embed]}, timeout=15)
        return f"Pergerakan Discord: HTTP {r.status_code}"
    except requests.RequestException as e:
        return f"Pergerakan Discord: gagal kirim ({type(e).__name__})"


def saring_cooldown(hasil, now=None, path=STATE):
    """Pair yang sudah dinotifikasi tidak dikirim ulang selama HE_COOLDOWN_JAM jam.
    Mengembalikan daftar hasil untuk notifikasi Discord; pemantauan tetap memakai hasil asli."""
    now = now or datetime.now(timezone.utc)
    state = _muat(path)
    terakhir = {p: t for p, t in state.get("cooldown_terakhir", {}).items()
                if now - datetime.fromisoformat(t) < timedelta(hours=HE_COOLDOWN_JAM)}
    keluar = []
    for r in hasil:
        if r.get("status") == "SENTUH":
            if r["pair"] in terakhir:
                r = {**r, "status": "cooldown aktif"}
            else:
                terakhir[r["pair"]] = now.isoformat()
        keluar.append(r)
    state["cooldown_terakhir"] = terakhir
    _simpan(state, path)
    return keluar


def jalankan(hasil, data, url, now=None):
    """Satu run: cek pemantauan lama, catat pair baru, simpan state, arsipkan yang selesai, kirim hasil dan pergerakan."""
    now = now or datetime.now(timezone.utc)
    state = _muat()
    state, selesai = cek(state, data, now)
    sent = [r for r in hasil if r.get("status") == "SENTUH"]
    state = buka(state, sent, now)
    _simpan(state)
    _arsip(selesai)
    msg = kirim(url, selesai, len(state["aktif"]))
    return msg + "\n" + kirim_pergerakan(url, state["aktif"])

def run(data, url, now=None):
    """Satu run skema. data: dict pair -> DataFrame. Return daftar pesan untuk ditampilkan."""
    hasil = []
    for p in PAIRS:
        h = data.get(p)
        if h is None:
            hasil.append(dict(pair=p, status="file tidak ada"))
            continue
        r = analisa(p, h)
        hasil.append(r or dict(pair=p, status="data tidak cukup"))
    laporan = tulis(hasil, HE_REPORT)
    hasil_note = saring_cooldown(hasil, now=now)          # pair dalam cooldown tidak dikirim ulang
    _catat_dilewati(hasil, hasil_note)
    return [laporan, kirim_discord(url, hasil_note), jalankan(hasil, data, url, now=now)]
