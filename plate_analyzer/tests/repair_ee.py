"""Чистка мусорных записей по эстонским снимкам и повторный прогон.

Удаляет следы старого бага (склейка «444ZZZESTASINFO…» ушла в BY temporary)
и снимает отметку «уже обработано» с трёх эстонских фото, чтобы main.py
обработал их заново уже новым кодом.
"""

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import main  # noqa: E402
from storage.database import DEFAULT_DB_PATH  # noqa: E402

NAMES = ("540ecees-960.jpg", "ydn497wvmzve1.png", "license-plate-estonia.jpg")

connection = sqlite3.connect(DEFAULT_DB_PATH)

for name in NAMES:
    connection.execute(
        "DELETE FROM processed_files WHERE image_path LIKE ?",
        (f"%{name}",),
    )

rows = connection.execute(
    "SELECT id, number FROM vehicles WHERE number LIKE '444ZZZESTA%'"
).fetchall()

for vehicle_id, number in rows:
    connection.execute("DELETE FROM observations WHERE vehicle_id = ?", (vehicle_id,))
    connection.execute("DELETE FROM vehicles WHERE id = ?", (vehicle_id,))
    print("Удалён мусор:", number)

connection.commit()
connection.close()

main.main()
