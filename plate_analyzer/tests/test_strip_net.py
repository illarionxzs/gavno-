"""Тесты нейросетевого чтеца кода на евро-полосе.

Запуск:

    .venv\\Scripts\\python.exe tests\\test_strip_net.py

Если модель не обучена (нет models/strip_code/model.pt), тесты помечаются
как пропущенные — пайплайн при этом работает на обычном OCR.
"""

import sys
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

from ocr.recognizer import OCRRecognizer  # noqa: E402
from recognition.common.eu_strip import (  # noqa: E402
    read_strip_code,
    strip_code_from_detections,
)
from recognition.common.strip_code_net import DEFAULT_READER  # noqa: E402

passed = 0
failed = []
skipped = 0

STRIPS = ROOT / "tests" / "fixtures" / "strips"
PHOTOS = ROOT / "images" / "sample1"


def check(label, condition, details=""):
    global passed
    if condition:
        passed += 1
    else:
        failed.append(f"{label}: {details}")


if not DEFAULT_READER.available():
    print("модель не найдена — тесты чтеца полосы пропущены")
    skipped = 1
else:
    check("модель загружается", DEFAULT_READER._load())

    # На реальных полосах сеть должна либо угадать, либо промолчать —
    # но не выдать уверенно другую страну.
    expectations = {
        "ee_444zzz": {"EE", None},
        "ee_555kgb": {"EE", None},
        "nl_gl267h": {"NL", None},
        "de_ssv705": {None},          # 17x33 px, читать нечего
    }

    for name, allowed in expectations.items():
        path = STRIPS / f"{name}.png"
        if not path.exists():
            skipped += 1
            continue

        strip = cv2.imread(str(path))
        code, probability = DEFAULT_READER.predict(strip)

        if code is not None:
            from recognition.europe.formats import STRIP_CODES

            country = STRIP_CODES.get(code)
            check(
                f"сеть {name}",
                country in allowed,
                f"получено {code!r} ({country}), ожидалось {allowed}",
            )
        else:
            check(f"сеть {name} промолчала", None in allowed, f"ожидалось {allowed}")

# =========================================================
# ИНТЕГРАЦИЯ: read_strip_code на реальных фото
# =========================================================

ocr = OCRRecognizer()

PHOTO_EXPECTATIONS = {
    "nl_gl267h.jpg": "NL",
    "540ecees-960.jpg": "EE",
    "ydn497wvmzve1.png": "EE",
    "fr_225amn34.jpg": "FR",   # код «F» читается только блоком внутри полосы
    "it_ab695th.jpg": "IT",    # узкая «I», которую OCR читает как «H»
    "ge_el101da.jpg": "GE",    # полоса с флагом: находится по облаку синих пикселей
}

for name, expected in PHOTO_EXPECTATIONS.items():
    path = PHOTOS / name
    if not path.exists():
        skipped += 1
        continue

    from recognition.common.plate_detector import PlateDetector

    detector = PlateDetector()
    image = cv2.imread(str(path))
    crop = detector.detect(image).get("crop")

    if crop is None:
        failed.append(f"детектор не нашёл номер на {name}")
        continue

    # Как в main.py: сначала OCR по самой полосе, затем блок OCR,
    # лежащий внутри полосы (код «F» на французском знаке читается только так).
    code = read_strip_code(crop, ocr)
    if code is None:
        code = strip_code_from_detections(ocr.recognize(crop), crop)

    check(f"полоса {name}", code == expected, f"{code} != {expected}")

print("=" * 60)
print(f"Пройдено: {passed}")
print(f"Провалено: {len(failed)}")
if skipped:
    print(f"Пропущено блоков: {skipped}")

for item in failed:
    print("  [FAIL]", item)

print("=" * 60)
sys.exit(1 if failed else 0)
