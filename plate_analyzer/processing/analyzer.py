"""
Движок распознавания номерных знаков.

Здесь собрана вся логика, которая раньше жила в main.py:
детекция номера, OCR, определение фона, временных номеров,
классификация страны и типа ТС. Модуль ничего не знает о GUI
и о базе данных — он только анализирует изображение.
"""

from __future__ import annotations

import hashlib
import io
import contextlib
import re
from dataclasses import dataclass, field
from pathlib import Path

import cv2

from recognition.asia_router import classify_asia, read_country_mark
from recognition.common.eu_strip import (
    has_eu_strip,
    read_strip_code,
    strip_code_from_detections,
)
from recognition.common.plate_types import TYPE_UNCLASSIFIED
from recognition.country_router import choose_country_result
from recognition.eu_router import classify_eu
from recognition.text_selector import select_eu_plate

from app_paths import CROPS_DIR, IMAGES_DIR, MODELS_DIR, PROJECT_ROOT

DEFAULT_IMAGES_DIR = IMAGES_DIR
DEFAULT_CROPS_DIR = CROPS_DIR

IMAGE_EXTENSIONS = {
    ".jpg", ".jpeg", ".jpe", ".jfif", ".png", ".bmp", ".tif", ".tiff", ".webp"
}

# Сохранять ли в базу номера, у которых не удалось определить страну.
# Они пишутся с кодом «??», чтобы не терять распознанные знаки.
SAVE_UNKNOWN_COUNTRY = True


def _looks_like_plate(text: str) -> bool:
    """Похож ли текст на номер, а не на обрывок надписи с рамки."""
    cleaned = re.sub(r"[^A-Z0-9]", "", str(text or "").upper())

    if not 5 <= len(cleaned) <= 9:
        return False

    has_letter = any("A" <= char <= "Z" for char in cleaned)
    has_digit = any(char.isdigit() for char in cleaned)

    return has_letter and has_digit

# =========================================================
# БЕЛОРУССКИЕ МАСКИ ДЛЯ СТРОГОЙ ВАЛИДАЦИИ
# =========================================================
BY_PLATE_MASKS = [
    r"^\d{4}[ABCEHIKMOPTX]{2}$",
    r"^\d{4}[ABCEHIKMOPTX]{3}$",
    r"^[ABCEHIKMOPTX]{2}\d{4}$",
    r"^[ABCEHIKMOPTX]\d{4}[ABCEHIKMOPTX]$",
    r"^[ABCEHIKMOPTX]\d{5}$",
    r"^\d{4}(BN|BT|GS|GK|MO|MG|MH|MI|TK|EK|ME)$",
    r"^[1-8](TAX|TBX|TEX)\d{4}$",
    r"^[1-8][ABCEHIKMOPTX]{3}\d{4}$",
    r"^(CD|CC)\d{4}[1-8]$",
    r"^\d{4}[ABCEHIKMOPTX]{2}[1-8]$",
    r"^[ABCEHIKMOPTX]{2}\d{4}[1-8]$",
    r"^[ABCEHIKMOPTX]\d{4}[ABCEHIKMOPTX][1-8]$",
    r"^E\d{3}[ABCEHIKMOPTX]{2}[1-8]$",
    r"^[ABCEHIKMOPTX]{2}E\d{3}[1-8]$",
    r"^[ABCEHIKMOPTX]{2}\d{4}[ \-]?0$",
]

STATUS_RECOGNIZED = "recognized"
STATUS_NO_PLATE = "no_plate"
STATUS_UNRECOGNIZED = "unrecognized"
STATUS_CANCELLED = "cancelled"
STATUS_ERROR = "error"


class DependencyError(RuntimeError):
    """Не установлены библиотеки, нужные для распознавания."""


@dataclass
class AnalysisResult:
    status: str
    image_path: str
    source_path: str | None = None
    result: dict | None = None
    crop_path: str | None = None
    plate_color: str | None = None
    confidence: float = 0.0
    error: str | None = None
    log: list[str] = field(default_factory=list)

    @property
    def number(self) -> str | None:
        return (self.result or {}).get("number")

    @property
    def vehicle_type(self) -> str | None:
        return (self.result or {}).get("type")


def clean_and_normalize_ocr_text(text: str) -> str:
    """Очищает OCR-текст и заменяет частые ошибки распознавания."""
    if not text:
        return ""
    text = text.upper()

    cyr_to_lat = {
        "А": "A", "В": "B", "С": "C", "Е": "E", "Н": "H",
        "І": "I", "К": "K", "М": "M", "О": "O", "Р": "P",
        "Т": "T", "Х": "X", "Б": "B",
    }
    for cyr, lat in cyr_to_lat.items():
        text = text.replace(cyr, lat)

    fixes = {"Z": "2", "Q": "O", "D": "0", "F": "E"}
    for bad, good in fixes.items():
        text = text.replace(bad, good)

    return re.sub(r"[^A-Z0-9\-]", "", text)


def reconstruct_two_line_plate(word_results) -> str:
    """Собирает двухстрочный номер по посимвольным координатам."""
    if not word_results:
        return ""

    all_chars = []
    for block in word_results:
        if not isinstance(block, (list, tuple)):
            continue
        for item in block:
            if not isinstance(item, (list, tuple)) or len(item) != 3:
                continue
            char, score, box = item
            if not box or len(box) != 4:
                continue

            ys = [point[1] for point in box]
            xs = [point[0] for point in box]
            all_chars.append({
                "char": str(char),
                "x": sum(xs) / len(xs),
                "y": sum(ys) / len(ys),
                "score": float(score),
            })

    if not all_chars:
        return ""

    y_coords = [c["y"] for c in all_chars]
    y_middle = (min(y_coords) + max(y_coords)) / 2.0

    top_line = sorted(
        [c for c in all_chars if c["y"] < y_middle], key=lambda c: c["x"]
    )
    bottom_line = sorted(
        [c for c in all_chars if c["y"] >= y_middle], key=lambda c: c["x"]
    )

    return "".join(c["char"] for c in top_line) + "".join(
        c["char"] for c in bottom_line
    )


def find_best_valid_detection(all_variants, log=None):
    """Проверяет все источники OCR по списку масок."""
    for variant in all_variants:
        if not variant:
            continue

        for item in variant:
            raw_text = item.get("text", "")
            cleaned = clean_and_normalize_ocr_text(raw_text)

            for pattern in BY_PLATE_MASKS:
                if re.fullmatch(pattern, cleaned.replace("-", "")):
                    if log:
                        log(f"[VALIDATOR] Найден валидный номер по маске: {cleaned}")
                    item["text"] = cleaned
                    return [item]

        combined_raw = "".join(str(d.get("text", "")) for d in variant)
        combined_cleaned = clean_and_normalize_ocr_text(combined_raw)
        for pattern in BY_PLATE_MASKS:
            if re.fullmatch(pattern, combined_cleaned.replace("-", "")):
                if log:
                    log(f"[VALIDATOR] Найдена валидная склейка по маске: {combined_cleaned}")
                if variant:
                    variant[0]["text"] = combined_cleaned
                    return [variant[0]]

    return None


class PlateAnalyzer:
    """Лениво загружает ML-модели и обрабатывает одно изображение."""

    def __init__(
            self,
            images_dir=DEFAULT_IMAGES_DIR,
            crops_dir=DEFAULT_CROPS_DIR,
            verbose=False,
    ):
        self.images_dir = Path(images_dir)
        self.crops_dir = Path(crops_dir)
        self.verbose = verbose
        self._loaded = False

    # =====================================================
    # ИНИЦИАЛИЗАЦИЯ МОДЕЛЕЙ
    # =====================================================

    def load(self):
        if self._loaded:
            return

        try:
            from rapidocr import RapidOCR
        except ImportError as exc:
            raise DependencyError(
                "Не установлена библиотека rapidocr.\n\n"
                "Установите зависимости командой:\n"
                "    pip install -r requirements.txt"
            ) from exc

        try:
            from ultralytics import YOLO  # noqa: F401
        except ImportError as exc:
            raise DependencyError(
                "Не установлена библиотека ultralytics (YOLO).\n\n"
                "Установите зависимости командой:\n"
                "    pip install -r requirements.txt"
            ) from exc

        from ocr.recognizer import OCRRecognizer
        from recognition.belarus import BelarusClassifier
        from recognition.russia.classifier import RussiaClassifier
        from recognition.kazakhstan_ugrozhaet_nam_bombardirovkoy.classifier import (
            KazakhstanClassifier,
        )
        from recognition.belarus.temporary_detector import TemporaryPlateDetector
        from recognition.common.plate_background_detector import (
            PlateBackgroundDetector,
        )
        from recognition.common.plate_detector import PlateDetector

        self.plate_detector = PlateDetector(
            model_path=MODELS_DIR / "license-plate-finetune-v1n.pt"
        )
        self.ocr = OCRRecognizer()
        # Используем один и тот же экземпляр RapidOCR: второй экземпляр
        # загружал те же ONNX-модели и заметно увеличивал время старта.
        self.debug_ocr = self.ocr.ocr
        self.background_detector = PlateBackgroundDetector()
        self.temporary_detector = TemporaryPlateDetector()
        self.belarus_classifier = BelarusClassifier()
        self.russia_classifier = RussiaClassifier()
        self.kazakhstan_classifier = KazakhstanClassifier()

        self._loaded = True

    @property
    def is_ready(self):
        return self._loaded

    # =====================================================
    # ПУБЛИЧНЫЙ API
    # =====================================================

    def process(self, image_path, source_path=None, log=None, cancel_event=None):
        """
        Анализирует одну фотографию.

        cancel_event — threading.Event; если он установлен, обработка
        прерывается между этапами и возвращается статус cancelled.
        Возвращает AnalysisResult. Исключения не пробрасываются:
        ошибка сохраняется в поле error.
        """
        image_path = Path(image_path)
        source_path = source_path or str(image_path)
        messages = []
        collected = []

        def emit(message):
            messages.append(str(message))
            if log is not None:
                log(str(message))

        def is_cancelled():
            return cancel_event is not None and cancel_event.is_set()

        try:
            if is_cancelled():
                return AnalysisResult(
                    status=STATUS_CANCELLED,
                    image_path=str(image_path),
                    source_path=source_path,
                )

            self.load()
            with contextlib.ExitStack() as stack:
                if not self.verbose:
                    stack.enter_context(contextlib.redirect_stdout(io.StringIO()))

                result = self._process_impl(
                    image_path, source_path, emit, collected, is_cancelled,
                )
            result.log = messages
            return result

        except DependencyError as exc:
            return AnalysisResult(
                status=STATUS_ERROR,
                image_path=str(image_path),
                source_path=source_path,
                error=str(exc),
                log=messages,
            )
        except Exception as exc:  # noqa: BLE001 — макет должен переживать сбои
            return AnalysisResult(
                status=STATUS_ERROR,
                image_path=str(image_path),
                source_path=source_path,
                error=str(exc),
                log=messages,
            )

    # =====================================================
    # ОСНОВНОЙ ПАЙПЛАЙН
    # =====================================================

    def _process_impl(
        self, image_path, source_path, emit, collected, is_cancelled=None
    ):
        if is_cancelled is None:
            def is_cancelled():
                return False

        def cancelled_result(crop_path=None, plate_color=None):
            emit("Обработка отменена.")
            return AnalysisResult(
                status=STATUS_CANCELLED,
                image_path=str(image_path),
                source_path=source_path,
                crop_path=str(crop_path) if crop_path else None,
                plate_color=plate_color,
            )

        emit(f"Фотография: {source_path}")

        image = self._imread(image_path)
        if image is None:
            raise ValueError("Не удалось открыть изображение")

        emit(f"Размер исходного фото: {image.shape[1]} x {image.shape[0]}")

        if is_cancelled():
            return cancelled_result()

        # -------------------------------------------------
        # DETECTION
        # -------------------------------------------------
        plate_result = self.plate_detector.detect(image)
        plate_crop = plate_result.get("crop")

        if is_cancelled():
            return cancelled_result()

        if plate_crop is None or plate_crop.size == 0:
            emit("Номер не найден.")
            return AnalysisResult(
                status=STATUS_NO_PLATE,
                image_path=str(image_path),
                source_path=source_path,
            )

        crop_path = self._save_crop(image_path, plate_crop)
        emit(f"Кроп сохранён: {crop_path}")

        enlarged = cv2.resize(
            plate_crop, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC
        )

        # -------------------------------------------------
        # PLATE COLOR
        # -------------------------------------------------
        background_result = self.background_detector.detect(plate_crop)
        plate_color = background_result.get("color")
        emit(f"Цвет фона номера: {plate_color!r}")

        # -------------------------------------------------
        # ЕВРО-ПОЛОСА
        # Код страны на полосе — самый надёжный признак, поэтому читаем
        # его до OCR номера: он помогает выбрать правильный блок текста
        # и развести одинаковые форматы разных стран.
        # -------------------------------------------------
        has_strip = has_eu_strip(plate_crop)
        strip_code = read_strip_code(plate_crop, self.ocr) if has_strip else None
        emit(f"Полоса: {has_strip}, код страны: {strip_code!r}")

        if is_cancelled():
            return cancelled_result(crop_path, plate_color)

        # -------------------------------------------------
        # OCR
        #
        # Раньше здесь выполнялось 6–7 полных проходов OCR на каждое
        # фото: исходное изображение, кроп, увеличенный кроп,
        # бинаризация и отдельный debug-проход. Это главная причина
        # медленной работы.
        #
        # Теперь один проход по кропу даёт и текст, и посимвольные
        # боксы. Дополнительные проходы запускаются только как
        # fallback, если номер не удалось определить.
        # -------------------------------------------------
        debug_result = self.debug_ocr(
            plate_crop,
            return_word_box=True,
            return_single_char_box=True,
        )
        word_results = getattr(debug_result, "word_results", None)
        crop_detections = self._detections_from_ocr_result(debug_result)

        if not crop_detections:
            # Debug-проход не дал текста — пробуем обычный OCR кропа.
            crop_detections = self.ocr.recognize(plate_crop)

        if is_cancelled():
            return cancelled_result(crop_path, plate_color)

        two_line_text = reconstruct_two_line_plate(word_results)
        two_line_variant = (
            [{
                "text": two_line_text,
                "confidence": 0.85,
                "box": [[0, 0], [0, 0], [0, 0], [0, 0]],
            }]
            if two_line_text
            else []
        )

        first_variants = [two_line_variant, crop_detections]
        valid_detections = find_best_valid_detection(first_variants, log=emit)

        upscaled_detections = []
        processed_detections = []
        original_detections = []

        # Fallback 1: увеличенный кроп.
        if valid_detections is None and not is_cancelled():
            upscaled_detections = self.ocr._run_ocr(enlarged)
            valid_detections = find_best_valid_detection(
                [upscaled_detections], log=emit
            )

        # Fallback 2: кроп с локальным контрастом и бинаризацией.
        if valid_detections is None and not is_cancelled():
            processed_crop = self.ocr._preprocess_for_ocr(enlarged)
            processed_detections = self.ocr._run_ocr(processed_crop)
            valid_detections = find_best_valid_detection(
                [processed_detections], log=emit
            )

        # Fallback 3: полный кадр. Самый дорогой проход, поэтому он
        # выполняется только если по кропу вообще нет детекций.
        if (
            valid_detections is None
            and not crop_detections
            and not upscaled_detections
            and not processed_detections
            and not is_cancelled()
        ):
            original_detections = self.ocr.recognize(image)
            valid_detections = find_best_valid_detection(
                [original_detections], log=emit
            )

        if is_cancelled():
            return cancelled_result(crop_path, plate_color)

        detections = (
            valid_detections
            or crop_detections
            or upscaled_detections
            or processed_detections
            or original_detections
        )

        for detection in detections:
            emit(
                "OCR: "
                f"{detection.get('text', 'N/A')}, "
                f"уверенность {detection.get('confidence', 0.0):.2f}"
            )

        # Полоса мелкая и OCR по ней не пошёл, но сам проход по знаку
        # мог прочитать код («F», «D», «NL») отдельным блоком внутри
        # полосы — забираем его оттуда.
        if has_strip and strip_code is None:
            block_code = strip_code_from_detections(crop_detections, plate_crop)
            if block_code:
                strip_code = block_code
                emit(f"[EU] Код страны из блока OCR внутри полосы: {block_code}")

        # -------------------------------------------------
        # ВЫБОР НОМЕРА СРЕДИ OCR-БЛОКОВ (для PL/LT/LV/EE)
        #
        # В кроп попадает рамка дилера: «Audi Tallinn», «www.audi.ee»,
        # «Tel. 6112 000», «EST». normalize_detections склеивает всё
        # в одну строку, и европейский номер в ней тонет. Поэтому
        # ищем блок (или склейку соседних блоков), который целиком
        # похож на номер PL/LT/LV/EE.
        # -------------------------------------------------
        eu_selected = select_eu_plate(
            [
                crop_detections,
                upscaled_detections,
                processed_detections,
                original_detections,
            ],
            plate_color=plate_color,
            strip_code=strip_code,
        )

        if eu_selected:
            emit(
                f"[EU-текст] {eu_selected['text']} "
                f"из блоков {eu_selected['blocks']}"
            )

        # -------------------------------------------------
        # КОД СТРАНЫ НА ЗНАКЕ (Закавказье / Средняя Азия)
        #
        # У Азербайджана, Грузии, Армении, Киргизии, Таджикистана,
        # Узбекистана и Туркменистана нет синей евро-полосы, зато
        # код страны напечатан прямо на знаке слева. Берём его из
        # краевых OCR-блоков — это главный признак страны.
        # -------------------------------------------------
        asia_mark, asia_mark_text = (None, None)

        if not has_strip:
            for detection_set in (
                crop_detections,
                upscaled_detections,
                processed_detections,
            ):
                asia_mark, asia_mark_text = read_country_mark(detection_set)
                if asia_mark:
                    emit(
                        f"[ASIA] Код страны на знаке: "
                        f"{asia_mark_text!r} -> {asia_mark}"
                    )
                    break

        if is_cancelled():
            return cancelled_result(crop_path, plate_color)

        # -------------------------------------------------
        # TEMPORARY PLATE
        # -------------------------------------------------
        is_clearly_standard = any(
            re.fullmatch(
                r".*[A-Z]{1,2}\d*[1-8]",
                str(d.get("text", "")).replace("-", ""),
            )
            for d in detections
        ) if detections else False

        if is_clearly_standard:
            temporary_result = None
        else:
            temporary_result = self.temporary_detector.detect(
                image=plate_crop,
                detections=detections,
                word_results=word_results,
            )

        emit(f"Временный номер: {bool(temporary_result)}")

        if is_cancelled():
            return cancelled_result(crop_path, plate_color)

        # -------------------------------------------------
        # NORMALIZER
        # -------------------------------------------------
        from recognition.normalizer import normalize_detections

        normalized = normalize_detections(detections)

        if normalized is None:
            emit("Не удалось распознать номер.")
            return AnalysisResult(
                status=STATUS_UNRECOGNIZED,
                image_path=str(image_path),
                source_path=source_path,
                crop_path=str(crop_path),
                plate_color=plate_color,
            )

        country_code = normalized["country_code"]
        emit(f"Номер: {normalized['number']}")
        emit(f"Страна: {normalized['country']} ({country_code})")

        if is_cancelled():
            return cancelled_result(crop_path, plate_color)

        # -------------------------------------------------
        # ROUTER
        #
        # 1) синяя евро-полоса — самый надёжный признак (PL/LT/LV/EE);
        # 2) явный префикс/суффикс RU или KZ в OCR;
        # 3) иначе Беларусь (основной датасет) -> Европа;
        # 4) в конце — RU/KZ по маске, если всё выше не сработало.
        # -------------------------------------------------
        if has_strip and strip_code is None:
            emit(
                "[EU] Полоса есть, но код страны на ней не читается "
                "(мелко/смазано) — страна определена только по формату."
            )

        # Для Европы берём номер, выбранный из OCR-блоков (без текста
        # рамки), а не склейку всех блоков. Если выбрать не удалось —
        # работаем как раньше, по нормализованной строке.
        eu_number = (
            eu_selected["text"]
            if eu_selected
            else normalized["raw_text"]
        )

        eu_result = classify_eu(
            number=eu_number,
            strip_code=strip_code,
            plate_color=plate_color,
        )

        asia_result = classify_asia(
            number=eu_number,
            country_mark=asia_mark,
            plate_color=plate_color,
        )

        if asia_result:
            emit(
                f"[ASIA-кандидат] {asia_result['country_code']} "
                f"({asia_result.get('category_name')}), "
                f"регион {asia_result.get('region') or '-'}, "
                f"уверенность {asia_result.get('confidence')}"
            )
            if asia_result.get("ambiguous"):
                emit(
                    f"[ASIA-кандидат] Неоднозначно, ещё подходят: "
                    f"{', '.join(asia_result.get('alternatives', []))}"
                )

        if eu_result:
            emit(
                f"[EU-кандидат] {eu_result['country_code']} "
                f"({eu_result.get('category_name')}), "
                f"уверенность {eu_result.get('confidence')}"
            )
            if eu_result.get("ambiguous"):
                emit(
                    f"[EU-кандидат] Неоднозначно, ещё подходят: "
                    f"{', '.join(eu_result.get('alternatives', []))}"
                )

        result = None

        # 1. Полоса на знаке. «Не классифицирован» (страна по полосе, но
        #    формат незнакомый) приоритет не перебивает: сначала пробуем
        #    опознать номер как BY/RU/KZ.
        if (
            has_strip
            and eu_result is not None
            and eu_result.get("type") != TYPE_UNCLASSIFIED
        ):
            result = eu_result

        # Всё остальное собирают маршрутизаторы. Порядок и приоритеты
        # описаны в recognition/country_router.py; здесь только вызов.
        fallback_result = None

        if country_code in ("RU", "KZ"):
            national = (
                self.russia_classifier
                if country_code == "RU"
                else self.kazakhstan_classifier
            )
            fallback_result = national.classify(
                number=normalized["number"],
                country_code=country_code,
                plate_color=plate_color,
                vehicle_type=None,
                image=plate_crop,
                detections=detections,
                word_results=word_results,
            )
            if fallback_result and fallback_result.get("type") == "unknown":
                fallback_result = None

        # Беларусь — основной датасет: спрашиваем всегда, когда страна
        # не задана явным кодом.
        if fallback_result is None and not has_strip and asia_mark is None:
            by_result = self.belarus_classifier.classify(
                number=normalized["number"],
                country_code=country_code or "BY",
                temporary_detected=(
                    temporary_result.get("detected", False)
                    if temporary_result
                    else False
                ),
                plate_color=plate_color,
                vehicle_type=None,
                image=plate_crop,
                detections=detections,
                word_results=word_results,
            )
            if by_result and by_result.get("type") != "unknown":
                fallback_result = by_result

        # RU тоже может определиться по маске, если код страны в OCR
        # не прочитался: его формат строже европейского.
        if fallback_result is None and country_code is None and asia_mark is None:
            ru_candidate = self.russia_classifier.classify(
                number=normalized["number"],
                country_code="RU",
                plate_color=plate_color,
                vehicle_type=None,
                image=plate_crop,
                detections=detections,
                word_results=word_results,
            )
            if ru_candidate and ru_candidate.get("type") != "unknown":
                fallback_result = ru_candidate

        if result is None:
            result = choose_country_result(
                number=eu_number,
                asia_result=asia_result,
                eu_result=eu_result,
                fallback_result=fallback_result,
                country_code=country_code,
            )

        if is_cancelled():
            return cancelled_result(crop_path, plate_color)

        if not result or result.get("type") == "unknown":
            # Последний шанс: номер прочитан, но страну определить не
            # удалось. Не выбрасываем его — сохраняем с пометкой «??»,
            # чтобы его можно было найти в базе и разобрать руками.
            fallback_number = normalized["number"]

            if SAVE_UNKNOWN_COUNTRY and _looks_like_plate(fallback_number):
                result = {
                    "number": fallback_number,
                    "country": "Неизвестно",
                    "country_code": "??",
                    "type": TYPE_UNCLASSIFIED,
                    "region_code": None,
                    "region": None,
                    "category": "UNKNOWN",
                    "category_name": "Страна не определена",
                    "confidence": 0.3,
                    "ocr_corrected": False,
                    "ocr_original": None,
                }
                emit(
                    "[!] Страна не определена — сохраняю номер "
                    f"«{fallback_number}» с кодом «??»"
                )
            else:
                emit("Номер не соответствует известному формату.")
                return AnalysisResult(
                    status=STATUS_UNRECOGNIZED,
                    image_path=str(image_path),
                    source_path=source_path,
                    crop_path=str(crop_path),
                    plate_color=plate_color,
                    confidence=float(normalized.get("confidence", 0.0)),
                )

        emit(
            f"Классификация: {result.get('type')} / "
            f"{result.get('region') or 'регион не указан'}"
        )

        return AnalysisResult(
            status=STATUS_RECOGNIZED,
            image_path=str(image_path),
            source_path=source_path,
            result=result,
            crop_path=str(crop_path),
            plate_color=plate_color,
            confidence=float(normalized.get("confidence", 0.0)),
        )

    # =====================================================
    # ВСПОМОГАТЕЛЬНЫЕ МЕТОДЫ
    # =====================================================

    @staticmethod
    def _detections_from_ocr_result(result):
        """Преобразует результат RapidOCR в список детекций приложения."""
        detections = []

        txts = getattr(result, "txts", None)
        boxes = getattr(result, "boxes", None)
        if txts is None or boxes is None:
            return detections

        scores = getattr(result, "scores", None) or []

        for box, text, score in zip(boxes, txts, scores):
            if not text or not str(text).strip():
                continue
            try:
                box_list = box.tolist()
            except AttributeError:
                box_list = box
            detections.append({
                "text": text,
                "confidence": float(score),
                "box": box_list,
            })

        return detections

    @staticmethod
    def _imread(path):
        """cv2.imread не умеет читать кириллические пути — читаем через numpy."""
        try:
            import numpy as np

            data = np.fromfile(str(path), dtype=np.uint8)
            if data.size == 0:
                return None
            return cv2.imdecode(data, cv2.IMREAD_COLOR)
        except Exception:
            return cv2.imread(str(path))

    def _save_crop(self, image_path, crop):
        try:
            relative = image_path.resolve().relative_to(
                self.images_dir.resolve()
            )
            crop_dir = self.crops_dir / relative.parent
            filename = (
                f"{relative.stem}__{relative.suffix[1:].lower()}_plate.jpg"
            )
        except ValueError:
            digest = hashlib.md5(
                str(image_path.resolve()).encode("utf-8")
            ).hexdigest()[:8]
            crop_dir = self.crops_dir / "external" / digest
            filename = f"{image_path.stem}_plate.jpg"

        crop_dir.mkdir(parents=True, exist_ok=True)
        crop_path = crop_dir / filename

        try:
            extension = crop_path.suffix or ".jpg"
            success, buffer = cv2.imencode(extension, crop)
            if success:
                buffer.tofile(str(crop_path))
            else:
                cv2.imwrite(str(crop_path), crop)
        except Exception:
            cv2.imwrite(str(crop_path), crop)

        return crop_path

    @staticmethod
    def collect_images(paths):
        """Разворачивает папки в список изображений."""
        images = []
        for path in paths:
            path = Path(path)
            if path.is_dir():
                images.extend(
                    sorted(
                        item
                        for item in path.rglob("*")
                        if item.is_file()
                        and item.suffix.lower() in IMAGE_EXTENSIONS
                    )
                )
            elif path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS:
                images.append(path)

        # Убираем дубликаты, сохраняя порядок.
        unique = []
        seen = set()
        for item in images:
            key = str(item.resolve()).lower()
            if key not in seen:
                seen.add(key)
                unique.append(item)
        return unique
