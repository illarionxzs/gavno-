"""Единая таксономия категорий номерных знаков.

Белорусский классификатор отдаёт результат такого вида::

    {
        "number": "1234AB5",
        "country": "Беларусь",
        "country_code": "BY",
        "type": "passenger",
        "region_code": "5",
        "region": "Минская область",
        "ocr_corrected": False,
        "ocr_original": None,
    }

Чтобы номера PL / LT / LV / EE попадали в ту же статистику и БД, их
классификаторы возвращают ровно тот же контракт и добавляют три поля:

* ``category``      — национальная категория знака (A1, B3, D1, ...);
* ``category_name`` — человекочитаемое название категории;
* ``confidence``    — насколько классификатор уверен (0..1), нужно
  маршрутизатору, чтобы разводить неоднозначные страны.

Тип (``type``) — общий для всех стран, чтобы в БД не появилось
десять разных названий одного и того же.
"""

# ---------------------------------------------------------
# ОБЩИЕ ТИПЫ (совпадают с белорусскими)
# ---------------------------------------------------------

TYPE_PASSENGER = "passenger"
TYPE_TRUCK = "truck"
TYPE_BUS = "bus"
TYPE_MOTORCYCLE = "motorcycle"
TYPE_MOPED = "moped"
TYPE_TRAILER = "trailer"
TYPE_QUADRICYCLE = "quadricycle"
TYPE_TAXI = "taxi"
TYPE_TRANSIT = "transit"
TYPE_TEMPORARY = "temporary"
TYPE_TRACTOR = "tractor"
TYPE_AGRICULTURAL = "agricultural"
TYPE_DIPLOMATIC = "diplomatic"
TYPE_CONSULAR = "consular"
TYPE_DIPLOMATIC_TRAILER = "diplomatic_trailer"
TYPE_POLICE = "police"
TYPE_MILITARY = "military"
TYPE_MILITARY_SPECIAL = "military_special"
TYPE_ELECTRIC = "electric"
TYPE_OLD = "old"
TYPE_CLASSIC = "classic"
TYPE_DEALER = "dealer"
TYPE_TESTING = "testing"
TYPE_PROFESSIONAL = "professional"
TYPE_CUSTOM = "custom"
TYPE_REDUCED = "reduced"
TYPE_RACING = "racing"
TYPE_UNCLASSIFIED = "unclassified"
TYPE_UNKNOWN = "unknown"


TYPE_TITLES = {
    TYPE_PASSENGER: "Легковой / грузовой / автобус",
    TYPE_TRUCK: "Грузовой",
    TYPE_BUS: "Автобус",
    TYPE_MOTORCYCLE: "Мотоцикл",
    TYPE_MOPED: "Мопед",
    TYPE_TRAILER: "Прицеп / полуприцеп",
    TYPE_QUADRICYCLE: "Квадрицикл",
    TYPE_TAXI: "Такси",
    TYPE_TRANSIT: "Транзитный",
    TYPE_TEMPORARY: "Временный",
    TYPE_TRACTOR: "Трактор / спецтехника",
    TYPE_AGRICULTURAL: "Сельхозтехника",
    TYPE_DIPLOMATIC: "Дипломатический",
    TYPE_CONSULAR: "Консульский",
    TYPE_DIPLOMATIC_TRAILER: "Дипломатический прицеп",
    TYPE_POLICE: "Милиция",
    TYPE_MILITARY: "Военный",
    TYPE_MILITARY_SPECIAL: "Военный / спецтранспорт",
    TYPE_ELECTRIC: "Электромобиль",
    TYPE_OLD: "Старый формат",
    TYPE_CLASSIC: "Ретро / олдтаймер",
    TYPE_DEALER: "Дилерский / торговый",
    TYPE_TESTING: "Испытательный",
    TYPE_PROFESSIONAL: "Профессиональный (тест-драйв)",
    TYPE_CUSTOM: "Индивидуальный / именной",
    TYPE_REDUCED: "Уменьшенный (US/JP)",
    TYPE_RACING: "Спортивный",
    TYPE_UNCLASSIFIED: "Тип не определён (страна по полосе)",
    TYPE_UNKNOWN: "Неизвестно",
}


def type_title(plate_type):
    """Русское название типа."""
    return TYPE_TITLES.get(plate_type, plate_type)


# ---------------------------------------------------------
# ОБЩИЕ ХЕЛПЕРЫ
# ---------------------------------------------------------

def clean_plate(number):
    """Оставляет только A-Z и 0-9 (дефисы, пробелы, точки уходят)."""
    if not number:
        return ""
    return "".join(
        char
        for char in str(number).upper()
        if "A" <= char <= "Z" or "0" <= char <= "9"
    )


def has_letter(value):
    return any("A" <= char <= "Z" for char in value)


def has_digit(value):
    return any("0" <= char <= "9" for char in value)


def make_result(
    *,
    number,
    country,
    country_code,
    plate_type,
    region_code=None,
    region=None,
    category=None,
    category_name=None,
    confidence=0.5,
    **extra,
):
    """Собирает результат в общем для всех стран формате."""
    result = {
        "number": number,
        "country": country,
        "country_code": country_code,
        "type": plate_type,
        "region_code": region_code,
        "region": region,
        "category": category,
        "category_name": category_name or type_title(plate_type),
        "confidence": round(float(confidence), 3),
        "ocr_corrected": False,
        "ocr_original": None,
    }
    result.update(extra)
    return result


def unknown_result(*, number, country, country_code, **extra):
    """Результат «не распознали» — как у белорусского классификатора."""
    result = make_result(
        number=number,
        country=country,
        country_code=country_code,
        plate_type=TYPE_UNKNOWN,
        confidence=0.0,
    )
    result.update(extra)
    return result
