"""Прогон движка распознавания на выбранных снимках с временными путями и БД.

    python tests/run_images.py de_mercedes.jpg 540ecees-960.jpg
"""

import os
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

names = sys.argv[1:] or ["540ecees-960.jpg", "ydn497wvmzve1.png"]

tmp = ROOT / "tests" / f"_tmp_runtime_{os.getpid()}"
if tmp.exists():
    shutil.rmtree(tmp, ignore_errors=True)

images = tmp / "images"
images.mkdir(parents=True)

for name in names:
    source = ROOT / "images" / "sample1" / name
    if not source.exists():
        print("Нет файла:", source)
        sys.exit(1)
    shutil.copy(source, images / name)

analyzer = PlateAnalyzer(images_dir=images, crops_dir=tmp / "results")
db = PlateDatabase(tmp / "check.db")

for name in names:
    image_path = images / name
    print("\n" + "=" * 65)
    print("Фотография:", name)
    result = analyzer.process(image_path, log=print)
    if result.status == STATUS_RECOGNIZED:
        saved = db.add_vehicle(result.result, str(image_path.resolve()))
        print("Сохранить в БД:", saved)
        print("Результат:", result.result)
    else:
        print("Статус:", result.status, result.error or "")
