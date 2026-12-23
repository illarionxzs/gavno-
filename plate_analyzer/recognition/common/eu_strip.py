import re

import cv2
import numpy as np

from ..europe.formats import STRIP_CODES

# Коды сортируем по длине: сначала «EST»/«SLO»/«SRB», потом «E»/«D»/«S».
_SORTED_STRIP_CODES = sorted(STRIP_CODES.items(), key=lambda item: -len(item[0]))

STRIP_WIDTH_RATIO = 0.14   # доля ширины номера, занимаемая полосой слева
MIN_BLUE_RATIO = 0.35      # минимальная доля синих пикселей в полосе
BLUE_LOWER = (100, 80, 40)
BLUE_UPPER = (130, 255, 255)


def _blue_ratio(image):
    if image is None or image.size == 0:
        return 0.0
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    blue = cv2.inRange(hsv, BLUE_LOWER, BLUE_UPPER)
    return float(blue.mean()) / 255.0


def _find_strip(plate_img):
    """Ищет синюю полосу слева.

    Кадр от детектора часто шире самого знака (в него попадает бампер и
    рамка), поэтому «взять 14% слева на всю высоту» не работает. Ищем
    самый крупный синий вертикальный прямоугольник в левой части кадра.
    """
    box = _find_strip_box(plate_img)

    if box is None:
        return None

    x0, y0, x1, y1 = box
    strip = plate_img[y0:y1, x0:x1]

    if strip.size == 0:
        return None

    return strip


def _find_strip_box(plate_img):
    """Границы синей полосы: (x0, y0, x1, y1) или None."""
    h, w = plate_img.shape[:2]

    if h < 16 or w < 40:
        return None

    # Быстрый путь: знак уже обрезан плотно (однострочный, вытянутый).
    if w >= h * 1.8:
        width = max(1, int(w * STRIP_WIDTH_RATIO))
        strip = plate_img[:, :width]
        if _blue_ratio(strip) >= MIN_BLUE_RATIO:
            return (0, 0, width, h)

    # Основной путь: синяя маска в левой части кадра.
    left_zone = plate_img[:, : max(1, int(w * 0.45))]
    hsv = cv2.cvtColor(left_zone, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, BLUE_LOWER, BLUE_UPPER)

    box = _strip_box_from_contours(mask, h, w)

    if box is None:
        # Флаг и код делят полосу на куски, и морфология их разрывает —
        # тогда берём облако синих пикселей целиком.
        box = _strip_box_from_cloud(mask, h, w)

    if box is None:
        return None

    x0, y0, x1, y1 = box
    strip = plate_img[y0:y1, x0:x1]

    # Внутри полосы могут быть флаг и код, поэтому доля синего там ниже.
    if strip.size == 0 or _blue_ratio(strip) < 0.10:
        return None

    return box


def _pad_box(x, y, box_w, box_h, h, w, pad_x_ratio=0.15, pad_y_ratio=0.05):
    pad_x = max(1, int(box_w * pad_x_ratio))
    pad_y = max(1, int(box_h * pad_y_ratio))
    return (
        max(0, x - pad_x),
        max(0, y - pad_y),
        min(w, x + box_w + pad_x),
        min(h, y + box_h + pad_y),
    )


def _strip_box_from_contours(mask, h, w):
    """Полоса как плотный вертикальный прямоугольник."""
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
    closed = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    closed = cv2.morphologyEx(closed, cv2.MORPH_OPEN, kernel)

    contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    best = None
    best_area = 0

    for contour in contours:
        x, y, box_w, box_h = cv2.boundingRect(contour)

        if box_h < 0.15 * h or box_w > 0.30 * w or box_w < 3:
            continue
        if box_h / max(box_w, 1) < 0.8:
            continue

        area = box_w * box_h
        if area > best_area:
            best_area = area
            best = (x, y, box_w, box_h)

    if best is None:
        return None

    return _pad_box(*best, h, w)


def _strip_box_from_cloud(mask, h, w):
    """Полоса как облако синих пикселей (флаг/код не мешают)."""
    ys, xs = np.where(mask > 0)

    if len(ys) < 150:
        return None

    y_low, y_high = np.percentile(ys, [2, 98])
    x_low, x_high = np.percentile(xs, [2, 98])

    box_h = float(y_high - y_low)
    box_w = float(x_high - x_low)

    if box_h < 0.20 * h or box_w < 3 or box_w > 0.35 * w:
        return None

    if box_h / max(box_w, 1) < 0.8:
        return None

    return _pad_box(int(x_low), int(y_low), int(box_w), int(box_h), h, w)


def has_eu_strip(plate_img) -> bool:
    """Есть ли слева синяя евро-полоса (у Беларуси, России, Казахстана её нет)."""
    if plate_img is None or getattr(plate_img, "size", 0) == 0:
        return False
    return _find_strip(plate_img) is not None


def _box_aspect(points):
    """Отношение ширины к высоте по четырём точкам OCR-бокса."""
    if not points:
        return None

    try:
        xs = [float(point[0]) for point in points]
        ys = [float(point[1]) for point in points]
    except (TypeError, ValueError, IndexError):
        return None

    width = max(xs) - min(xs)
    height = max(ys) - min(ys)

    if height <= 0:
        return None

    return width / height



def _is_narrow_single_stroke(strip_img):
    """Похож ли единственный глиф внизу полосы на вертикальный штрих «I».

    На итальянских знаках «I» — это одна палочка, и OCR регулярно читает
    её как «H», «L» или «1». Смотрим на блоб: узкий (aspect <= 0.42) и
    ровно один вертикальный штрих в средних строках.
    """
    height, width = strip_img.shape[:2]
    bottom = strip_img[int(height * 0.45):, : max(1, int(width * 0.9))]

    if bottom.size == 0:
        return False

    gray = cv2.cvtColor(bottom, cv2.COLOR_BGR2GRAY)
    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    if binary.mean() > 127:
        binary = cv2.bitwise_not(binary)

    count, labels, stats, _ = cv2.connectedComponentsWithStats(binary, 8)

    if count <= 1:
        return False

    index = 1 + int(np.argmax(stats[1:, 4]))
    blob = (labels == index).astype(np.uint8)
    ys, xs = np.where(blob)

    if len(ys) == 0:
        return False

    top, bottom_y = int(ys.min()), int(ys.max())
    left, right = int(xs.min()), int(xs.max())

    box_w = right - left + 1
    box_h = bottom_y - top + 1

    if box_h <= 0 or box_w / box_h > 0.42:
        return False

    sub = blob[top:bottom_y + 1, left:right + 1]
    rows = range(max(1, sub.shape[0] // 3), max(2, 2 * sub.shape[0] // 3))

    runs = []

    for row in rows:
        line = sub[row]
        count_runs = 0
        previous = 0
        for value in line:
            if value and not previous:
                count_runs += 1
            previous = value
        runs.append(count_runs)

    if not runs:
        return False

    return int(np.median(runs)) == 1


def read_strip_code(plate_img, ocr_recognizer):
    """Читает код страны с полосы и возвращает код страны (AT, DE, EE, …).

    Полоса на снимке бывает совсем мелкой (десятки пикселей), поэтому
    пробуем несколько увеличений и бинаризацию: иногда код «D» или «EST»
    вытаскивается только так.
    """
    strip = _find_strip(plate_img)
    if strip is None:
        return None

    attempts = []

    for scale in (4, 8):
        big = cv2.resize(strip, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        gray = cv2.cvtColor(big, cv2.COLOR_BGR2GRAY)
        padded = cv2.copyMakeBorder(gray, 8, 8, 8, 8, cv2.BORDER_REPLICATE)

        attempts.append(cv2.cvtColor(padded, cv2.COLOR_GRAY2BGR))
        attempts.append(cv2.cvtColor(cv2.bitwise_not(padded), cv2.COLOR_GRAY2BGR))

        _, binary = cv2.threshold(padded, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        attempts.append(cv2.cvtColor(binary, cv2.COLOR_GRAY2BGR))
        attempts.append(cv2.cvtColor(cv2.bitwise_not(binary), cv2.COLOR_GRAY2BGR))

    for image in attempts:
        for det in ocr_recognizer._run_ocr(image):
            raw = str(det.get("text", "")).upper().strip()
            text = re.sub(r"[^A-Z]", "", raw)
            aspect = _box_aspect(det.get("box"))

            # «I» на итальянской полосе — узкий вертикальный штрих, и OCR
            # часто читает его как «H», «1» или «L». Если глиф узкий,
            # а прочитанная одиночная буква — нет, верим геометрии.
            if aspect is not None and aspect <= 0.45:
                if raw in ("1", "|", "I", "L") or (len(text) == 1 and text != "I"):
                    return STRIP_CODES.get("I")

            if not text:
                continue

            # Одиночная узкая палочка — это итальянская «I».
            if len(text) == 1 and text != "I" and _is_narrow_single_stroke(strip):
                return STRIP_CODES.get("I")

            # Сначала точное совпадение, потом вхождение кода.
            for code, country in _SORTED_STRIP_CODES:
                if text == code:
                    return country

            for code, country in _SORTED_STRIP_CODES:
                if len(text) > len(code) and (text.startswith(code) or text.endswith(code)):
                    return country

    # Детектор RapidOCR не находит одиночные буквы на узкой полосе —
    # пробуем распознавание без детектора на нижних 55-65% полосы.
    for ratio in (0.55, 0.65):
        height = strip.shape[0]
        top = int(height * (1.0 - ratio))
        crop = strip[top:, :]

        if crop.size == 0:
            continue

        big = cv2.resize(crop, None, fx=8, fy=8, interpolation=cv2.INTER_CUBIC)
        gray = cv2.cvtColor(big, cv2.COLOR_BGR2GRAY)
        _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        rec_image = cv2.cvtColor(binary, cv2.COLOR_GRAY2BGR)

        for det in ocr_recognizer._run_rec_only(rec_image):
            text = re.sub(r"[^A-Z]", "", str(det.get("text", "")).upper())

            # Однобуквенные коды здесь не берём: без бокса и контекста
            # «F» читается как «L», «I» как «1» — слишком легко перепутать
            # Францию с Люксембургом.
            if len(text) < 2:
                continue

            for code, country in _SORTED_STRIP_CODES:
                if len(code) < 2:
                    continue
                if text == code:
                    return country

    # OCR не осилил (мелкая или смазанная полоса) — пробуем нейросетевой
    # чтец. Он включается только при очень высокой уверенности.
    try:
        from .strip_code_net import DEFAULT_READER

        label, probability = DEFAULT_READER.predict(strip)
    except Exception:
        label, probability = None, 0.0

    if label:
        return STRIP_CODES.get(label)

    return None
def strip_code_from_detections(detections, plate_img):
    """Код страны из OCR-блока, который целиком лежит внутри синей полосы.

    Бывает, что сама полоса мелкая и OCR по ней не идёт, но общий проход
    по знаку всё равно читает «F», «D» или «NL» отдельным блоком.
    """
    if not detections:
        return None

    box = _find_strip_box(plate_img)

    if box is None:
        return None

    x0, y0, x1, y1 = box
    pad = 2

    for detection in detections:
        text = re.sub(r"[^A-Z]", "", str(detection.get("text", "")).upper())

        if text not in STRIP_CODES:
            continue

        points = detection.get("box")

        if not points:
            continue

        xs = [float(point[0]) for point in points]
        ys = [float(point[1]) for point in points]

        if (
            min(xs) >= x0 - pad
            and max(xs) <= x1 + pad
            and min(ys) >= y0 - pad
            and max(ys) <= y1 + pad
        ):
            return STRIP_CODES[text]

    return None