"""Pengaturan khusus skema Historikal Entry. Ubah di sini saja, tidak memengaruhi Bollinger.
"""
from config import PAIRS, DATA_DIR  # daftar pair dan folder data bersama

VERSI_KODE = "v10"                      # ditulis di setiap record arsip; ubah saat logika berubah
HE_DILEWATI = "database/historikal_entry_dilewati.jsonl"   # sinyal yang tidak diambil beserta alasannya

# ---------------- Historikal Entry ----------------
HE_REPORT = "reports/historikal_entry.md"
HE_STATE = "state/historikal_entry.json"
HE_ARSIP = "database/historikal_entry.jsonl"

PIP_TOUCH = 3                # jarak menyentuh level (pip)
TP_BASE = 10                 # TP baseline laporan (pip)
SL_MIN, SL_MAX = 10, 30      # batas SL (pip)
ER_WIN = 20                  # efficiency ratio: jendela bar
ER_Q = 0.6                   # persentil ambang tren kuat
ER_HIST = 1440               # riwayat bar untuk persentil tren
OS_Q, OB_Q = 0.2, 0.8        # persentil stochastic untuk OS/OB
OSC_HIST = 500               # riwayat bar untuk persentil stochastic
BB_PERIOD = 20               # Bollinger Band: periode rata-rata
BB_STD = 2                   # Bollinger Band: jumlah standar deviasi

MAKS_JAM = 6                 # pemantauan berhenti setelah jam ini
MAKS_CEK = 24                # atau setelah jumlah cek ini
HE_TP_PEMANTAUAN = 10          # TP pemantauan hasil (pip)
TERCATAT_SIMPAN_JAM = 48     # riwayat bar sumber disimpan sekian jam
HE_COOLDOWN_JAM = 6          # pair yang sudah dinotifikasi tidak dikirim ulang selama ini (jam)
HE_MAKS_PER_LEVEL = {"USDCAD": 3, "EURAUD": 3}   # maks entry per pair+level (semua arah); pair lain tidak dibatasi
HE_HANYA_SEARAH = True   # True: hanya entry searah OS/OB yang dikirim, dicatat, dan dipantau
HE_LEWATI = [("support", "BUY")]   # pasangan (tipe, arah) yang dilewati: tidak dikirim, dicatat, atau dipantau
