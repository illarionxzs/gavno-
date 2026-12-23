"""Выбор настоящего номера среди OCR-блоков.

Проблема, которую решает модуль: OCR читает не только номер, но и рамку
дилера («Audi Tallinn»), сайт («www.audi.ee»), телефон («Tel. 6112 000»)
и код страны на полосе («EST»). ``normalize_detections`` склеивает все
блоки в одну строку — белорусские маски это переживают (их проверяет
``find_best_valid_detection``), а европейские номера превращаются в
кашу из 40 символов и не распознаются вообще.

Модуль перебирает отдельные блоки и их склейки (соседние блоки слева
направо), проверяет каждый классификаторами PL/LT/LV/EE и возвращает
самый правдоподобный вариант.
"""

from .common.plate_types import clean_plate, has_digit, has_letter
from .eu_router import classify_eu

MIN_LENGTH = 5
MAX_LENGTH = 9

# Ниже этой уверенности формат считаем случайным совпадением.
MIN_FORMAT_CONFIDENCE = 0.55

# Штраф за склейку нескольких OCR-блоков.
MERGE_PENALTY = 0.04


def _center_x(detection, fallback):
    box = detection.get("box")
    if not box:
        return fallback
    try:
        xs = [float(point[0]) for point in box]
    except (TypeError, ValueError, IndexError):
        return fallback
    return sum(xs) / len(xs)


def _ordered(detections):
    ordered = []
    for index, detection in enumerate(detections or []):
        if not isinstance(detection, dict) or not detection.get("text"):
            continue
        ordered.append((_center_x(detection, index), detection))
    ordered.sort(key=lambda item: item[0])
    return [detection for _, detection in ordered]


def _confidence(detection):
    try:
        return float(detection.get("confidence") or 0.0)
    except (TypeError, ValueError):
        return 0.0


def select_eu_plate(detection_sets, plate_color=None, strip_code=None):
    """Возвращает лучший вариант: dict с text/result/confidence или None.

    ``detection_sets`` — список наборов OCR-блоков (кроп, увеличенный кроп,
    предобработанный кроп, исходное фото): перебираем все.
    ``strip_code`` — код страны с синей полосы (если прочитался): он помогает
    выбрать между похожими форматами и отсечь обрезанные блоки вроде «GL267»
    вместо «GL267H».
    """
    best = None

    for detections in detection_sets:
        ordered = _ordered(detections)

        for size in (1, 2, 3):
            for start in range(len(ordered) - size + 1):
                group = ordered[start:start + size]

                text = "".join(clean_plate(item.get("text")) for item in group)

                if not MIN_LENGTH <= len(text) <= MAX_LENGTH:
                    continue

                if not (has_letter(text) and has_digit(text)):
                    continue

                result = classify_eu(
                    text,
                    strip_code=strip_code,
                    plate_color=plate_color,
                )

                if not result:
                    continue

                if result["confidence"] < MIN_FORMAT_CONFIDENCE:
                    continue

                ocr_confidence = min(_confidence(item) for item in group)

                # Длинный вариант, покрывающий больше блоков, обычно и есть
                # весь номер: «8316VY68» лучше, чем «8316VY» (усечённая
                # склейка, которая тоже может сойти за чужой формат).
                length_score = min(len(text), MAX_LENGTH) / MAX_LENGTH

                score = (
                    0.55 * result["confidence"]
                    + 0.25 * ocr_confidence
                    + 0.20 * length_score
                )

                if best is None or score > best["score"]:
                    best = {
                        "score": score,
                        "text": text,
                        "result": result,
                        "blocks": [item.get("text") for item in group],
                    }

    return best
