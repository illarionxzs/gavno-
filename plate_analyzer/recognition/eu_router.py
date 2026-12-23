"""Маршрутизатор европейских стран.

Страны с отдельным «богатым» классификатором (PL, LT, LV, EE) опрашиваются
напрямую, остальная Европа — через общий ``EuropeClassifier`` по таблице
форматов.

Порядок принятия решения:

1. Если с синей полосы прочитан код страны — это и есть страна. Формат
   нужен только чтобы определить тип. Не сошёлся — отдаём «unclassified»
   с этой страной, но никогда не подменяем её другой.
2. Если кода нет — собираем кандидатов от всех стран и берём самого
   уверенного.
3. Если два кандидата почти равны по уверенности, помечаем результат как
   неоднозначный: ``ambiguous=True`` и список ``alternatives``.
"""

from .asia.regions import COUNTRY_NAMES as ASIA_COUNTRY_NAMES
from .estonia.classifier import EstoniaClassifier
from .europe.classifier import EuropeClassifier
from .europe.formats import (
    COUNTRY_NAMES,
    DEDICATED_COUNTRIES,
    STRIP_CODES,
)
from .latvia.classifier import LatviaClassifier
from .lithuania.classifier import LithuaniaClassifier
from .poland.classifier import PolandClassifier
from .common.plate_types import (
    TYPE_UNCLASSIFIED,
    clean_plate,
    has_digit,
    has_letter,
    make_result,
)

CLASSIFIERS = {
    "LT": LithuaniaClassifier(),
    "LV": LatviaClassifier(),
    "EE": EstoniaClassifier(),
    "PL": PolandClassifier(),
}

EUROPE = EuropeClassifier(exclude=DEDICATED_COUNTRIES)

# Насколько близкие confidence считаем ничьей. 0.12 подобран под семейства
# одинаковых шаблонов вроде «AAA 000» (LT/SE/FI/MT/CY/MD) и «AB 12345»
# (DK/NO): у них уверенность отличается на 0.03-0.08, и без полосы выбрать
# одну страну нельзя — честнее пометить результат как неоднозначный.
AMBIGUITY_DELTA = 0.12

# Ниже этого порога результат считаем мусором OCR.
MIN_CONFIDENCE = 0.35


def _normalize_strip_code(strip_code):
    """Приводит код с полосы к коду страны ('EST' -> 'EE', 'D' -> 'DE').

    Принимает и «сырой» код с полосы, и уже готовый код страны ('DE', 'EE'):
    так удобнее вызывать маршрутизатор из тестов и из внешнего кода.
    """
    if not strip_code:
        return None

    value = str(strip_code).upper().strip()

    if value in STRIP_CODES:
        return STRIP_CODES[value]

    if value in COUNTRY_NAMES or value in ASIA_COUNTRY_NAMES:
        return value

    return None


def _number_variants(number):
    """Варианты номера: OCR часто приклеивает к нему код с синей полосы.

    Например, «PLWE12345» или «JGR129LT». Сначала пробуем вариант без кода
    страны (он «чище»), затем исходную строку.
    """
    cleaned = "".join(
        char
        for char in str(number or "").upper()
        if "A" <= char <= "Z" or "0" <= char <= "9"
    )

    if not cleaned:
        return []

    # Коды длиннее двух символов и так не встречаются в начале номера,
    # а двухбуквенные снимаем только по краям: OCR часто приклеивает
    # к номеру текст с синей полосы.
    strip_tokens = (
        "EST", "POL", "SLO", "SRB", "BIH", "MNE", "FIN", "IRL", "RSM",
        "AND", "KOS", "RKS",
        "PL", "LT", "LV", "EE", "UK", "GB", "NL", "DE", "TR", "CH", "SK",
        "BG", "HR", "MK", "AL", "MD", "UA", "RO", "CZ", "DK", "GR", "IS",
    )

    stripped = []

    for code in strip_tokens:
        if len(cleaned) > len(code) + 3:
            if cleaned.startswith(code):
                stripped.append(cleaned[len(code):])
            if cleaned.endswith(code):
                stripped.append(cleaned[: -len(code)])

    result = []
    for variant in stripped + [cleaned]:
        if variant and variant not in result:
            result.append(variant)
    return result


def _classify_country(country_code, number, plate_color=None, **kwargs):
    """Классифицирует номер конкретной страной (для случая с полосой)."""
    if country_code in CLASSIFIERS:
        return CLASSIFIERS[country_code].classify(
            number=number,
            plate_color=plate_color,
            **kwargs,
        )
    return EUROPE.classify(
        number=number,
        country_code=country_code,
        plate_color=plate_color,
        **kwargs,
    )


def _unclassified_from_strip(country_code, number):
    """Результат «страна известна по полосе, формат — нет»."""
    cleaned = clean_plate(number)

    if not 5 <= len(cleaned) <= 9:
        return None

    if not (has_letter(cleaned) and has_digit(cleaned)):
        return None

    return make_result(
        number=cleaned,
        country=COUNTRY_NAMES.get(country_code, country_code),
        country_code=country_code,
        plate_type=TYPE_UNCLASSIFIED,
        region_code=None,
        region=None,
        category="STRIP",
        category_name="Страна по полосе, тип не определён",
        confidence=0.5,
        source="strip",
        strip_code=country_code,
        format_unknown=True,
    )


def classify_eu(number: str, strip_code: str = None, plate_color: str = None, **kwargs):
    """Возвращает результат лучшей европейской страны или None."""
    candidates = classify_eu_candidates(
        number=number,
        plate_color=plate_color,
        **kwargs,
    )

    strip = _normalize_strip_code(strip_code)

    if not candidates:
        # Ни один формат не совпал, но полоса читается — страна всё равно
        # известна, отдаём «не классифицирован».
        if strip is not None:
            unclassified = _unclassified_from_strip(strip, number)

            if unclassified is not None:
                return unclassified

        return None

    if strip is not None:
        own = [c for c in candidates if c["country_code"] == strip]

        if not own:
            # Низкий confidence мог отфильтровать «своего» — при наличии полосы
            # доверяем ей и спрашиваем классификатор напрямую.
            for variant in _number_variants(number) or [number]:
                direct = _classify_country(
                    strip,
                    number=variant,
                    plate_color=plate_color,
                    **kwargs,
                )
                if direct and direct.get("type") != "unknown":
                    own = [direct]
                    break

        if own:
            result = own[0]
            result["source"] = "strip"
            result["strip_code"] = strip
            result["confidence"] = min(1.0, result["confidence"] + 0.05)
            others = [c["country_code"] for c in candidates if c["country_code"] != strip]
            if others:
                result["alternatives"] = others
            return result

    if strip is not None:
        # Полоса прочитана — страна с неё главнее любого формата.
        # Формат нужен только чтобы понять тип; если не понял — отдаём
        # «не классифицирован», но страну не подменяем.
        unclassified = _unclassified_from_strip(strip, number)

        if unclassified is not None:
            unclassified["alternatives"] = [c["country_code"] for c in candidates]
            return unclassified

        if candidates:
            result = candidates[0]
            result["source"] = "strip_fallback"
            result["strip_code"] = strip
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


def classify_eu_candidates(number: str, plate_color: str = None, **kwargs):
    """Все подходящие варианты по странам, отсортированные по уверенности."""
    best_by_country = {}

    for variant in _number_variants(number):
        # Страны с отдельным классификатором.
        for country_code, classifier in CLASSIFIERS.items():
            try:
                result = classifier.classify(
                    number=variant,
                    plate_color=plate_color,
                    **kwargs,
                )
            except TypeError:
                result = classifier.classify(number=variant)

            _remember(best_by_country, result)

        # Остальная Европа.
        for result in EUROPE.matches(variant, plate_color=plate_color):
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
