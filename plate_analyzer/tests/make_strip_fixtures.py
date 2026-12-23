"""Нарезка реальных полос из тестовых фото в фикстуры.

    .venv\\Scripts\\python.exe tests\\make_strip_fixtures.py

Результат: tests/fixtures/strips/*.png + tests/fixtures/plates/*.jpg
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

from recognition.common.eu_strip import _find_strip  # noqa: E402
from recognition.common.plate_detector import PlateDetector  # noqa: E402

PHOTOS = {
    "nl_gl267h": ROOT / "images" / "sample1" / "nl_gl267h.jpg",
    "ee_555kgb": ROOT / "images" / "sample1" / "540ecees-960.jpg",
    "ee_444zzz": ROOT / "images" / "sample1" / "ydn497wvmzve1.png",
    "de_ssv705": ROOT / "tests" / "fixtures" / "photos" / "de_ssv705.jpg",
}

strips_dir = ROOT / "tests" / "fixtures" / "strips"
plates_dir = ROOT / "tests" / "fixtures" / "plates"
strips_dir.mkdir(parents=True, exist_ok=True)
plates_dir.mkdir(parents=True, exist_ok=True)

detector = PlateDetector()

for name, path in PHOTOS.items():
    if not path.exists():
        print(f"{name}: нет файла {path}")
        continue

    image = cv2.imread(str(path))
    plate = detector.detect(image)
    crop = plate.get("crop")

    if crop is None:
        print(f"{name}: номер не найден")
        continue

    cv2.imwrite(str(plates_dir / f"{name}.jpg"), crop)

    strip = _find_strip(crop)
    if strip is None:
        print(f"{name}: полоса не найдена")
        continue

    cv2.imwrite(str(strips_dir / f"{name}.png"), strip)
    print(f"{name}: кроп {crop.shape}, полоса {strip.shape}")
