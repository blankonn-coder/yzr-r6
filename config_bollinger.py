"""Pengaturan khusus skema Bollinger Entry. Ubah di sini saja, tidak memengaruhi Historikal.
"""
from config import PAIRS, DATA_DIR  # daftar pair dan folder data bersama

VERSI_KODE = "v10"                      # ditulis di setiap record arsip; ubah saat logika berubah
BBS_DILEWATI = "database/bollinger_entry_dilewati.jsonl"  # sinyal yang tidak diambil beserta alasannya

OS_Q, OB_Q = 0.2, 0.8        # persentil stochastic untuk OS/OB
OSC_HIST = 500               # riwayat bar untuk persentil stochastic
BB_PERIOD = 20               # Bollinger Band: periode rata-rata
BB_STD = 2                   # Bollinger Band: jumlah standar deviasi

# ---------------- Bollinger Entry (filter) ----------------
# Periode dan deviasi memakai BB_PERIOD dan BB_STD di atas.
BBS_REPORT = "reports/bollinger_entry.md"
BBS_STATE = "state/bollinger_entry.json"
BBS_ARSIP = "database/bollinger_entry.jsonl"
BBS_PANTUL_MIN, BBS_PANTUL_MAKS = 2, 5   # pantulan: sentuhan 2 sampai 5 candle sebelum candle terakhir
BBS_SL_BUFFER = 3                        # SL dan TP: level mingguan ditambah/dikurangi 3 pip
BBS_SL_MIN, BBS_SL_MAKS = 10, 30         # SL di luar batas ini: entry dilewati
BBS_TARGET_PIP = 10                      # profit dikunci saat harga sudah searah sejauh ini
BBS_MAKS_JAM = 24                        # evaluasi berhenti setelah jam ini
BBS_MAKS_CEK = 24                        # atau setelah jumlah candle 1 jam ini
