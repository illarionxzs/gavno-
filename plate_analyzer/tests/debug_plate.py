"""Диагностика одного снимка: что видит детектор, OCR и классификатор."""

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
from recognition.common.eu_strip import has_eu_strip, read_strip_code  # noqa: E402
from recognition.common.plate_background_detector import PlateBackgroundDetector  # noqa: E402
from recognition.common.plate_detector import PlateDetector  # noqa: E402
from recognition.eu_router import classify_eu  # noqa: E402
from recognition.normalizer import normalize_detections  # noqa: E402

path = Path(sys.argv[1])
image = cv2.imread(str(path))
print("Файл:", path)
print("Размер:", None if image is None else image.shape)

detector = PlateDetector()
ocr = OCRRecognizer()
background = PlateBackgroundDetector()

plate = detector.detect(image)
crop = plate.get("crop")
print("\n=== DETECTION ===")
print("bbox:", plate.get("box"), "conf:", plate.get("confidence"))
print("crop:", None if crop is None else crop.shape)

if crop is None:
    sys.exit(0)

cv2.imwrite(str(ROOT / "tests" / "_debug_crop.jpg"), crop)

color = background.detect(crop)
print("\n=== COLOR ===", color)
print("has_eu_strip:", has_eu_strip(crop))
print("strip_code:", read_strip_code(crop, ocr))

print("\n=== OCR ===")
variants = {
    "crop": ocr.recognize(crop),
    "upscaled": ocr._run_ocr(cv2.resize(crop, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)),
    "preprocessed": ocr._run_ocr(
        ocr._preprocess_for_ocr(
            cv2.resize(crop, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
        )
    ),
}
for name, detections in variants.items():
    print(f"[{name}]")
    for det in detections or []:
        print("   ", repr(det.get("text")), round(float(det.get("confidence", 0)), 3))

print("\n=== NORMALIZER ===")
normalized = normalize_detections(variants["crop"])
print(normalized)

raw = normalized["raw_text"] if normalized else ""
print("\n=== EU ===")
print(classify_eu(raw, plate_color=color["color"]))
