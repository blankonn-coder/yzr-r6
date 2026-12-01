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
SCHEMES = ["historikal_entry"]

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

MAKS_JAM = 6                 # pemantauan berhenti setelah jam ini
MAKS_CEK = 24                # atau setelah jumlah cek ini
HE_TP_PEMANTAUAN = 10          # TP pemantauan hasil (pip)
TERCATAT_SIMPAN_JAM = 48     # riwayat bar sumber disimpan sekian jam
HE_COOLDOWN_JAM = 6          # pair yang sudah dinotifikasi tidak dikirim ulang selama ini (jam)
HE_MAKS_PER_LEVEL = {"USDCAD": 3, "EURAUD": 3}   # maks entry per pair+level (semua arah); pair lain tidak dibatasi
