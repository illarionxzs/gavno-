"""Единая точка входа: номер -> страна -> тип -> регион.

Раньше ``main.py`` знал про каждую страну по отдельности: отдельная ветка
для RU, отдельная для KZ, а всё остальное уезжало в ``classify_eu``.
Теперь стран стало больше (Закавказье и Средняя Азия), и держать этот
список в ``main.py`` неудобно. Здесь он собран в одном месте:

* Беларусь — основной датасет проекта, проверяется по картинке и маске;
* Россия — код региона в конце номера;
* Казахстан и остальные страны региона — ``asia_router``;
* остальное — ``eu_router``.

Порядок важен. Казахстанский формат строгий (регион 01–20 прямо в
регулярке), поэтому проверяется раньше Беларуси и раньше Европы: иначе
«123ABC01» уезжает во французский старый формат, а закавказский
«90BE114» — в армянский.
"""

from .asia.regions import COUNTRY_NAMES as ASIA_COUNTRY_NAMES
from .asia_router import classify_asia
from .common.plate_types import TYPE_UNCLASSIFIED
from .eu_router import classify_eu

# Ниже этой уверенности «европейский» ответ считаем случайным и не
# даём ему перебить кандидата из региона.
EU_STRONG = 0.80

# Для региона порог выше: «AA123AA» есть и в Грузии, и в Армении, и в
# Азербайджане, поэтому с временным белорусским знаком спорит только
# совсем уверенный региональный ответ.
REGIONAL_STRONG = 0.85


def choose_country_result(*, number, asia_result, eu_result, fallback_result, country_code=None):
    """Выбирает итоговый результат из кандидатов разных маршрутизаторов.

    ``fallback_result`` — ответ национального классификатора (BY или RU):
    он обычно «слабый» по уверенности, потому что строится по картинке,
    а не по маске, но всё равно должен побеждать случайные совпадения.
    """
    # 1. Явный код страны в OCR (RU / KZ) — самый надёжный сигнал.
    if country_code in ("RU", "KZ") and fallback_result:
        if fallback_result.get("type") != "unknown":
            return fallback_result

    # 2. Формат с кодом региона (Закавказье, Средняя Азия, КЗ).
    asia_ok = asia_result and asia_result.get("type") != TYPE_UNCLASSIFIED

    # 3. Европа.
    eu_ok = eu_result and eu_result.get("type") != TYPE_UNCLASSIFIED

    if asia_ok and not eu_ok:
        return _prefer_stronger(asia_result, fallback_result, regional=True)

    if eu_ok and not asia_ok:
        return _prefer_stronger(eu_result, fallback_result, regional=False)

    if asia_ok and eu_ok:
        # Оба формата подошли: берём более уверенный, но если разница
        # меньше порога неоднозначности — он уже выставлен флагом
        # ``ambiguous`` внутри соответствующего маршрутизатора.
        asia_wins = asia_result.get("confidence", 0.0) >= eu_result.get("confidence", 0.0)
        return _prefer_stronger(
            asia_result if asia_wins else eu_result,
            fallback_result,
            regional=asia_wins,
        )

    # 4. Никто не опознал формат — отдаём то, что знает национальный
    #    классификатор, а если и он молчит, страну по полосе/коду знака.
    if fallback_result and fallback_result.get("type") != "unknown":
        return fallback_result

    return asia_result or eu_result


def _prefer_stronger(result, fallback_result, regional=False):
    """Национальный классификатор проигрывает только сильному формату.

    ``regional`` — результат пришёл из нашего региона (Закавказье,
    Средняя Азия, Казахстан). Там формат проверяет код региона в
    регулярке, поэтому это сильное свидетельство; но «AA123AA» есть и в
    Европе, так что Беларусь с временным знаком (её тип ставится по
    картинке) всё равно сохраняет приоритет.
    """
    if not result:
        return fallback_result

    if not fallback_result:
        return result

    if fallback_result.get("type") == "temporary":
        # «Временный» у BY ставится по картинке и легко срабатывает на
        # чужом знаке с рамкой. Верим формату только если он не может
        # быть виноват в путанице: европейский формат — любой достаточно
        # уверенный, региональный — только очень уверенный.
        threshold = REGIONAL_STRONG if regional else EU_STRONG
        if (result.get("confidence") or 0.0) >= threshold:
            return result
        return fallback_result

    # Национальный классификатор (BY / RU) — основной ответ этого
    # проекта. Формат перебивает его только будучи уверенным сильнее.
    if (fallback_result.get("confidence") or 0.0) >= (result.get("confidence") or 0.0):
        return fallback_result

    return result


def is_region_country(code):
    """Страна из нашего региона (Закавказье / Средняя Азия / КЗ)."""
    return code in ASIA_COUNTRY_NAMES


__all__ = [
    "choose_country_result",
    "classify_asia",
    "classify_eu",
    "is_region_country",
    "EU_STRONG",
]
