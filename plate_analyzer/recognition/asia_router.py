"""Маршрутизатор Закавказья и Средней Азии.

У этих стран нет синей евро-полосы, зато код страны (``AZ``, ``KG``,
``TJ``, ``UZ``…) обычно напечатан прямо на знаке слева. Его читает
``read_country_mark`` из краевых OCR-блоков, а маршрутизатор делает
выбор в таком порядке:

1. Код страны прочитан — страна с него главнее любого формата. Формат
   нужен только чтобы понять тип; если не понял — отдаём «не
   классифицирован», но страну не подменяем.
2. Кода нет — собираем кандидатов от всех стран и берём самого
   уверенного.
3. Если два кандидата почти равны, помечаем результат как неоднозначный:
   ``ambiguous=True`` и список ``alternatives``.

Отдельно о Казахстане: у него, как и у России, код страны пишется в
конце номера (``123ABC01``), и нормализатор срезает его раньше. Поэтому
``classify_asia`` вызывается до Беларуси, а его формат строгий (регион
01–20 проверяется в регулярке) — без кода региона казахстанский номер
не распознается.
"""

import re

from .asia.classifier import AsiaClassifier
from .asia.regions import (
    AZERBAIJAN_SPECIAL_SERIES,
    COUNTRY_NAMES,
    PLATE_CODES,
)
from .common.plate_types import (
    TYPE_UNCLASSIFIED,
    clean_plate,
    has_digit,
    has_letter,
    make_result,
)

ASIA = AsiaClassifier()

# Насколько близкие confidence считаем ничьей. Форматы Закавказья
# («AA123AA») почти неотличимы друг от друга, поэтому порог такой же,
# как у европейского маршрутизатора.
AMBIGUITY_DELTA = 0.12

# Ниже этого порога результат считаем мусором OCR.
MIN_CONFIDENCE = 0.35

# Сколько символов от начала/конца строки считаем краем знака, где
# печатается код страны. Дальше — это уже «AZ» внутри серии.
MARK_WINDOW = 4


def _number_variants(number):
    """Варианты номера: OCR часто приклеивает к нему код страны со знака.

    Например, «AZ 90 BE 114» склеивается в «AZ90BE114». Сначала пробуем
    вариант без кода страны, затем исходную строку.
    """
    cleaned = clean_plate(number)

    if not cleaned:
        return []

    stripped = []

    for code in PLATE_CODES:
        if len(cleaned) > len(code) + 4:
            if cleaned.startswith(code):
                stripped.append(cleaned[len(code):])
            if cleaned.endswith(code):
                stripped.append(cleaned[: -len(code)])

    # Кроме того, срезаем код страны с ЛЮБОГО края: при склейке блоков
    # код на знаке может оказаться не только в начале («AZ90BE114»), но и
    # где угодно относительно мусора OCR. Варианты без кода идут первыми,
    # поэтому лишние срезания безвредны: они просто не совпадут ни с
    # каким форматом.
    # Длина проверяется от коротких кодов к длинным: минимальный номер
    # здесь 7 символов («90BE114»), плюс код страны — 9, а с ещё одной
    # буквой в казахстанской серии («001 AB KZ 01») — 10.
    for length in (3, 2):
        if len(cleaned) > length + 5:
            head, tail = cleaned[:length], cleaned[-length:]
            head_ok = head in PLATE_CODES
            tail_ok = tail in PLATE_CODES

            if head_ok:
                stripped.append(cleaned[length:])
            if tail_ok:
                stripped.append(cleaned[:-length])

            # Номер, склеенный с кодом страны с ОБЕИХ сторон
            # («KZ001ABC01» — блок кода прочитан дважды, с начала и с
            # конца). Посередине остаётся ровно сам номер.
            if head_ok and tail_ok and len(cleaned) > 2 * length + 5:
                stripped.append(cleaned[length:-length])

    result = []
    for variant in stripped + [cleaned]:
        if variant and variant not in result:
            result.append(variant)
    return result


def read_country_mark(detections):
    """Страна по коду, напечатанному на знаке (краевой OCR-блок).

    Код ищется среди отдельных блоков: берутся те, что стоят в начале
    или в конце строки, и из них выбирается самый длинный известный код
    (``ARM`` раньше ``AM``). Возвращает (код страны, буквы кода) или
    (None, None).
    """
    if not detections:
        return None, None

    ordered = []

    for index, detection in enumerate(detections):
        if not isinstance(detection, dict) or not detection.get("text"):
            continue

        box = detection.get("box")
        centre = float(index)

        if box:
            try:
                xs = [float(point[0]) for point in box]
                centre = sum(xs) / len(xs)
            except (TypeError, ValueError, IndexError):
                pass

        ordered.append((centre, detection))

    if not ordered:
        return None, None

    ordered.sort(key=lambda item: item[0])
    texts = [clean_plate(item.get("text")) for _, item in ordered]

    edges = texts[:MARK_WINDOW] + texts[-MARK_WINDOW:]

    best_code = None
    best_mark = None

    for text in edges:
        if not text or not ("A" <= text[0] <= "Z"):
            continue
        # Блок «кода страны» — короткий: «AZ», «AZE», «UZB», «KZ».
        if len(text) > 3:
            continue
        if text in PLATE_CODES:
            if best_mark is None or len(text) > len(best_mark):
                best_mark = text
                best_code = PLATE_CODES[text]

    return best_code, best_mark


def _special_series(country_code, number):
    """Служебные серии Азербайджана: 10 AZ 100, 10 AP 100, 10 PA 100…"""
    if country_code != "AZ":
        return None

    match = re.match(r"^(\d{2})([A-Z]{2})\d{3}$", number)

    if not match:
        return None

    region_code, series = match.groups()
    title = AZERBAIJAN_SPECIAL_SERIES.get(series)

    if title is None:
        return None

    from .asia.regions import region_name as _region_name

    return make_result(
        number=number,
        country="Азербайджан",
        country_code="AZ",
        plate_type="police" if series in ("AP", "YP") else "custom",
        region_code=region_code,
        region=_region_name("AZ", region_code),
        category=f"SERIES-{series}",
        category_name=title,
        confidence=0.88,
    )


def _classify_country(country_code, number, plate_color=None, **kwargs):
    """Классифицирует номер конкретной страны (для случая с кодом на знаке)."""
    special = _special_series(country_code, clean_plate(number))

    if special is not None:
        return special

    return ASIA.classify(
        number=number,
        country_code=country_code,
        plate_color=plate_color,
        **kwargs,
    )


def _unclassified_from_mark(country_code, number):
    """Результат «страна известна по коду на знаке, формат — нет»."""
    cleaned = clean_plate(number)

    if not 4 <= len(cleaned) <= 9:
        return None

    if not (has_letter(cleaned) and has_digit(cleaned)):
        return None

    return make_result(
        number=cleaned,
        country=COUNTRY_NAMES.get(country_code, country_code),
        country_code=country_code,
        plate_type=TYPE_UNCLASSIFIED,
        category="MARK",
        category_name="Страна по коду на знаке, тип не определён",
        confidence=0.5,
        source="plate_mark",
        strip_code=country_code,
        format_unknown=True,
    )


def _normalize_mark(country_mark):
    """Приводит код со знака к коду страны ('AZE' -> 'AZ', 'AZ' -> 'AZ')."""
    if not country_mark:
        return None

    value = str(country_mark).upper().strip()

    if value in PLATE_CODES:
        return PLATE_CODES[value]

    if value in COUNTRY_NAMES:
        return value

    return None


def classify_asia(number: str, country_mark: str = None, plate_color: str = None, **kwargs):
    """Возвращает результат лучшей страны региона или None."""
    candidates = classify_asia_candidates(
        number=number,
        plate_color=plate_color,
        **kwargs,
    )

    mark = _normalize_mark(country_mark)

    if not candidates:
        if mark is not None:
            unclassified = _unclassified_from_mark(mark, number)

            if unclassified is not None:
                return unclassified

        return None

    if mark is not None:
        own = [c for c in candidates if c["country_code"] == mark]

        if not own:
            # Низкий confidence мог отфильтровать «своего» — при наличии
            # кода на знаке доверяем ему и спрашиваем классификатор напрямую.
            for variant in _number_variants(number) or [number]:
                direct = _classify_country(
                    mark,
                    number=variant,
                    plate_color=plate_color,
                    **kwargs,
                )
                if direct and direct.get("type") != "unknown":
                    own = [direct]
                    break

        if own:
            result = own[0]
            result["source"] = "plate_mark"
            result["strip_code"] = mark
            result["confidence"] = min(1.0, result["confidence"] + 0.05)
            others = [c["country_code"] for c in candidates if c["country_code"] != mark]
            if others:
                result["alternatives"] = others
            return result

        # Код прочитан — страна с него главнее любого формата.
        unclassified = _unclassified_from_mark(mark, number)

        if unclassified is not None:
            unclassified["alternatives"] = [c["country_code"] for c in candidates]
            return unclassified

        if candidates:
            result = candidates[0]
            result["source"] = "plate_mark_fallback"
            result["strip_code"] = mark
            return result

        return None

    result = candidates[0]

    if len(candidates) > 1:
        runner_up = candidates[1]
        if result["confidence"] - runner_up["confidence"] < AMBIGUITY_DELTA:
            result["ambiguous"] = True
            result["alternatives"] = [c["country_code"] for c in candidates[1:]]

    result.setdefault("source", "format")
    return result


def classify_asia_candidates(number: str, plate_color: str = None, **kwargs):
    """Все подходящие варианты по странам, отсортированные по уверенности."""
    best_by_country = {}

    for variant in _number_variants(number):
        for result in ASIA.matches(variant, plate_color=plate_color):
            _remember(best_by_country, result)

    candidates = list(best_by_country.values())
    candidates.sort(key=lambda item: item.get("confidence", 0.0), reverse=True)
    return candidates


def _remember(best_by_country, result):
    if not result or result.get("type") == "unknown":
        return

    if result.get("confidence", 0.0) < MIN_CONFIDENCE:
        return

    code = result["country_code"]
    previous = best_by_country.get(code)

    if previous is None or result["confidence"] > previous["confidence"]:
        best_by_country[code] = result
