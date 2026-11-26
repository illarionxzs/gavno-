import re


COUNTRY_CODES = {
    "BY": "Беларусь",
    'RU': 'Россия'
}


def clean_text(text: str) -> str:
    """
    Приводит OCR-текст к единому виду.

    Например:
        "BY AK-5725-6" -> "BYAK57256"
        " by "         -> "BY"
    """

    if not text:
        return ""

    text = text.upper()

    # Оставляем только латинские буквы и цифры.
    text = re.sub(r"[^A-Z0-9]", "", text)

    return text


def find_country_code(text: str):
    """
    Ищет код страны в начале или конце строки.

    Например:
        BYAK57256 -> BY, Беларусь, AK57256
        AK57256BY -> BY, Беларусь, AK57256
        AK57256   -> None, None, AK57256
    """

    text = clean_text(text)

    for code in COUNTRY_CODES:
        if text.startswith(code):
            return (
                code,
                COUNTRY_CODES[code],
                text[len(code):]
            )

        if text.endswith(code):
            return (
                code,
                COUNTRY_CODES[code],
                text[:-len(code)]
            )

    return None, None, text


def extract_country_from_detections(detections: list):
    """
    Ищет отдельный код страны среди всех OCR-детекций.

    Например:

        [
            {"text": "AK5725-6", "confidence": 1.0},
            {"text": "BY", "confidence": 1.0}
        ]

    -> ("BY", "Беларусь")
    """

    for detection in detections:
        text = clean_text(detection["text"])

        if text in COUNTRY_CODES:
            return (
                text,
                COUNTRY_CODES[text]
            )

    return None, None


def merge_detections(detections: list) -> str:
    """
    Объединяет все OCR-детекции в одну строку.

    Например:

        ["AK5725-6", "BY"]
        -> "AK57256BY"
    """

    parts = []

    for detection in detections:
        text = clean_text(detection["text"])

        if text:
            parts.append(text)

    return "".join(parts)


def normalize_detections(detections: list) -> dict | None:
    """
    Главная функция нормализации.

    Принимает весь результат OCR и возвращает
    единый нормализованный объект.
    """

    if not detections:
        return None

    # --------------------------------------------------
    # 1. Ищем отдельный код страны
    # --------------------------------------------------

    country_code, country = extract_country_from_detections(
        detections
    )

    # --------------------------------------------------
    # 2. Объединяем OCR-детекции
    # --------------------------------------------------

    combined_text = merge_detections(detections)

    if not combined_text:
        return None

    # --------------------------------------------------
    # 3. Если отдельного BY нет,
    #    ищем его внутри общей строки
    # --------------------------------------------------

    if country_code is None:
        (
            country_code,
            country,
            combined_text
        ) = find_country_code(combined_text)

    # --------------------------------------------------
    # 4. Если BY был отдельной детекцией,
    #    удаляем его только с начала или конца
    # --------------------------------------------------

    elif combined_text.startswith(country_code):

        combined_text = combined_text[
            len(country_code):
        ]

    elif combined_text.endswith(country_code):

        combined_text = combined_text[
            :-len(country_code)
        ]

    # --------------------------------------------------
    # 5. Средняя уверенность OCR
    # --------------------------------------------------

    confidences = [
        float(detection["confidence"])
        for detection in detections
        if "confidence" in detection
    ]

    if confidences:
        confidence = sum(confidences) / len(confidences)
    else:
        confidence = 0.0

    # --------------------------------------------------
    # 6. Возвращаем результат
    # --------------------------------------------------

    return {
        "raw_detections": detections,
        "raw_text": combined_text,
        "number": combined_text,
        "country_code": country_code,
        "country": country,
        "confidence": confidence,
    }


if __name__ == "__main__":

    tests = [
        [
            {
                "text": "AK5725-6",
                "confidence": 1.0
            },
            {
                "text": "BY",
                "confidence": 1.0
            }
        ],

        [
            {
                "text": "BYAK5725-6",
                "confidence": 1.0
            }
        ],

        [
            {
                "text": "BY AK5725-6",
                "confidence": 1.0
            }
        ],

        [
            {
                "text": "AK5725-6 BY",
                "confidence": 0.95
            }
        ],
    ]

    for detections in tests:

        result = normalize_detections(detections)

        print("=" * 50)

        for detection in detections:
            print(
                f"OCR: {detection['text']} "
                f"({detection['confidence']:.2f})"
            )

        print("NORMALIZED:")
        print(result)

# Импортируем ваш белорусский классификатор
from recognition.belarus.classifier import BelarusClassifier

# Создаем экземпляр классификатора глобально (или внутри функции)
belarus_classifier = BelarusClassifier()


def normalize_detections(
    detections: list, image=None, word_results=None
) -> dict | None:
    """Главная функция нормализации."""

    if not detections:
        return None

    # 1. Ищем отдельный код страны
    country_code, country = extract_country_from_detections(detections)

    # 2. Объединяем OCR-детекции
    combined_text = merge_detections(detections)

    if not combined_text:
        return None

    # 3. Если отдельного BY нет, ищем его внутри общей строки
    if country_code is None:
        country_code, country, combined_text = find_country_code(combined_text)

    elif combined_text.startswith(country_code):
        combined_text = combined_text[len(country_code):]

    elif combined_text.endswith(country_code):
        combined_text = combined_text[:-len(country_code)]

    # Средняя уверенность OCR
    confidences = [
        float(detection["confidence"])
        for detection in detections
        if "confidence" in detection
    ]
    confidence = sum(confidences) / len(confidences) if confidences else 0.0

    # Подключаем классификатор Беларуси
    classification_result = belarus_classifier.classify(
        number=combined_text,
        country_code=country_code or "BY",
        image=image,
        word_results=word_results,
        detections=detections,
    )

    return {
        "raw_detections": detections,
        "raw_text": combined_text,
        "number": classification_result.get("number", combined_text),
        "country_code": classification_result.get("country_code", country_code),
        "country": classification_result.get("country", country),
        "vehicle_type": classification_result.get("type"),
        "region_code": classification_result.get("region_code"),
        "region": classification_result.get("region"),
        "confidence": confidence,
    }