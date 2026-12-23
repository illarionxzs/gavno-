"""Проверка поддержки форматов файлов (.jfif и другие).

Запуск:

    .venv\\Scripts\\python.exe tests\\test_formats.py
"""

import shutil
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import main  # noqa: E402

passed = 0
failed = []


def check(label, condition, details=""):
    global passed
    if condition:
        passed += 1
    else:
        failed.append(f"{label}: {details}")


# =========================================================
# РАСШИРЕНИЯ
# =========================================================

EXPECTED = {".jpg", ".jpeg", ".jpe", ".jfif", ".png", ".bmp", ".tif", ".tiff", ".webp"}

for extension in EXPECTED:
    check(
        f"расширение {extension}",
        extension in main.IMAGE_EXTENSIONS,
        f"нет в IMAGE_EXTENSIONS: {sorted(main.IMAGE_EXTENSIONS)}",
    )

# =========================================================
# РЕАЛЬНЫЙ .jfif ПРОХОДИТ ФИЛЬТР И ЧИТАЕТСЯ
# =========================================================

tmp = Path(tempfile.mkdtemp(prefix="plate_jfif_"))

try:
    source = np.zeros((120, 360, 3), dtype=np.uint8)
    source[:] = (240, 240, 240)
    cv2.putText(
        source,
        "AB 123 CD",
        (20, 80),
        cv2.FONT_HERSHEY_SIMPLEX,
        1.4,
        (20, 20, 20),
        3,
        cv2.LINE_AA,
    )

    # PIL умеет сохранять JPEG с любым расширением.
    jfif_path = tmp / "plate.jfif"
    Image.fromarray(cv2.cvtColor(source, cv2.COLOR_BGR2RGB)).save(
        jfif_path,
        format="JPEG",
        quality=90,
    )

    check("файл создан", jfif_path.exists())

    image = cv2.imread(str(jfif_path))
    check("cv2 читает .jfif", image is not None, "imread вернул None")

    if image is not None:
        check("размер совпадает", image.shape[:2] == source.shape[:2], str(image.shape))

    # Тот же фильтр, что и в main.py.
    found = [
        path
        for path in tmp.rglob("*")
        if path.is_file() and path.suffix.lower() in main.IMAGE_EXTENSIONS
    ]
    check(".jfif попадает в список файлов", len(found) == 1, f"найдено: {found}")

    # Верхний регистр расширения тоже должен работать.
    upper_path = tmp / "UPPER.JFIF"
    shutil.copy(jfif_path, upper_path)
    found_upper = [
        path
        for path in tmp.rglob("*")
        if path.is_file() and path.suffix.lower() in main.IMAGE_EXTENSIONS
    ]
    check("верхний регистр .JFIF", len(found_upper) == 2, f"найдено: {len(found_upper)}")

finally:
    shutil.rmtree(tmp, ignore_errors=True)

# =========================================================
# ИТОГИ
# =========================================================

print("=" * 60)
print(f"Пройдено: {passed}")
print(f"Провалено: {len(failed)}")

for item in failed:
    print("  [FAIL]", item)

print("=" * 60)
sys.exit(1 if failed else 0)
