"""SEMUA pengaturan ada di file ini.

- PAIRS: pair yang dipantau.
- SCHEMES: skema yang dijalankan (nama file skema tanpa .py).
- Parameter tiap skema ada di bagian skemanya.

Menambah skema baru: buat file <nama>.py dengan fungsi run(data, url, now=None),
lalu tulis <nama> di SCHEMES. Laporan, state, dan arsip memakai nama itu di folder reports/, state/, database/.
"""

# ---------------- Umum ----------------
PAIRS = ["AUDUSD", "EURAUD", "EURCAD", "EURGBP", "EURJPY", "EURNZD", "EURUSD",
         "GBPUSD", "NZDUSD", "USDCAD", "USDCHF"]
DATA_DIR = "data/1h"                     # diisi oleh fetch_1h.py, tidak disimpan di repo
SCHEMES = ["historikal_entry", "bollinger_entry"]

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

# ---------------- Bollinger Entry (filter) ----------------
# Periode dan deviasi memakai BB_PERIOD dan BB_STD di atas.
BBS_REPORT = "reports/bollinger_entry.md"
BBS_STATE = "state/bollinger_entry.json"
BBS_ARSIP = "database/bollinger_entry.jsonl"
BBS_PANTUL_MIN, BBS_PANTUL_MAKS = 2, 5   # pantulan: sentuhan 2 sampai 5 candle sebelum candle terakhir
BBS_SL_BUFFER = 3                        # SL dan TP: level mingguan ditambah/dikurangi 3 pip
BBS_SL_MIN, BBS_SL_MAKS = 10, 30         # SL di luar batas ini: entry dilewati
BBS_TARGET_PIP = 10                      # profit dikunci saat harga sudah searah sejauh ini
BBS_MAKS_JAM = 6                         # evaluasi berhenti setelah jam ini
BBS_MAKS_CEK = 24                        # atau setelah jumlah candle 1 jam ini
