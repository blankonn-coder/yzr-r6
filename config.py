"""Pengaturan bersama. Pengaturan tiap skema ada di file sendiri:
- config_historikal.py  -> skema historikal_entry
- config_bollinger.py   -> skema bollinger_entry

Menambah skema baru: buat file <nama>.py dengan fungsi run(data, url, now=None),
buat config_<nama>.py untuk parameternya, lalu tulis <nama> di SCHEMES.
"""

PAIRS = ["AUDUSD", "EURAUD", "EURCAD", "EURGBP", "EURJPY", "EURNZD", "EURUSD",
         "GBPUSD", "NZDUSD", "USDCAD", "USDCHF"]
DATA_DIR = "data/1h"                     # diisi oleh fetch_1h.py, tidak disimpan di repo
SCHEMES = ["historikal_entry", "bollinger_entry"]
