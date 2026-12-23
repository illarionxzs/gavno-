import compileall
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

ok = compileall.compile_dir(
    str(ROOT / "recognition"),
    quiet=1,
    force=True,
    legacy=False,
)
print("compileall recognition:", "OK" if ok else "FAIL")

for extra in ("main.py", "storage/database.py"):
    path = ROOT / extra
    ok2 = compileall.compile_file(str(path), quiet=1, force=True, legacy=False)
    print(f"compile {extra}:", "OK" if ok2 else "FAIL")

# Регрессия по Беларуси: классификатор не должен был сломаться.
from recognition.belarus.classifier import BelarusClassifier  # noqa: E402
from recognition.russia.classifier import RussiaClassifier  # noqa: E402
from recognition.kazakhstan_ugrozhaet_nam_bombardirovkoy.classifier import (  # noqa: E402
    KazakhstanClassifier,
)

by = BelarusClassifier()
ru = RussiaClassifier()
kz = KazakhstanClassifier()

by_cases = {
    "1234AB5": ("passenger", "5"),
    "AB12341": ("truck", "1"),
    "A1234B1": ("trailer", "1"),
    "1TAX1234": ("taxi", "1"),
    "CD12347": ("diplomatic", "7"),
    "E123AB5": ("electric", "5"),
    "AB1234": ("old", None),
    "1234BN": ("police", "1"),
}
for number, (expected_type, expected_region) in by_cases.items():
    result = by.classify(number=number)
    status = "OK" if result["type"] == expected_type and result["region_code"] == expected_region else "FAIL"
    print(f"BY {number}: {status} type={result['type']} region={result['region_code']}")

ru_result = ru.classify(number="A123BC77", country_code="RU")
print("RU A123BC77:", ru_result["type"], ru_result["region"])
kz_result = kz.classify(number="123ABC01", country_code="KZ")
print("KZ 123ABC01:", kz_result["type"])

# Детектор цвета фона на синтетических картинках.
import numpy as np  # noqa: E402

from recognition.common.plate_background_detector import PlateBackgroundDetector  # noqa: E402

detector = PlateBackgroundDetector()

samples = {
    "white": (245, 245, 245),
    "red": (0, 0, 200),
    "yellow": (0, 220, 240),
    "green": (120, 200, 90),
    "blue": (200, 60, 30),
    "black": (20, 20, 20),
}
for expected, bgr in samples.items():
    image = np.full((60, 300, 3), bgr, dtype=np.uint8)
    detected = detector.detect(image)
    print(f"color {expected}: {detected['color']} ({detected['confidence']})")
