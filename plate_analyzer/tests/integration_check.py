"""Интеграционная проверка: один реальный снимок через весь пайплайн.

Чтобы не трогать боевую БД и папку images, используем временные пути.
"""

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

from processing.analyzer import STATUS_RECOGNIZED, PlateAnalyzer  # noqa: E402
from storage.database import PlateDatabase  # noqa: E402

# Папку держим внутри проекта: пути кропов считаются относительно неё.
tmp = ROOT / "tests" / "_tmp_runtime"
if tmp.exists():
    shutil.rmtree(tmp)
images = tmp / "images"
images.mkdir(parents=True)
crops = tmp / "results"

sample = ROOT / "test_images" / "belarus_sample" / "10740075.jpg"
image_path = images / sample.name
shutil.copy(sample, image_path)

analyzer = PlateAnalyzer(images_dir=images, crops_dir=crops)
result = analyzer.process(image_path, log=print)

if result.status != STATUS_RECOGNIZED:
    print("FAIL:", result.status, result.error)
    sys.exit(1)

db = PlateDatabase(tmp / "check.db")
saved = db.add_vehicle(result.result, str(image_path.resolve()))
print("Результат:", result.result)
print("Сохранено:", saved)

print("\nВременная папка:", tmp)
