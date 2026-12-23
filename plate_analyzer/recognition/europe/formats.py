"""Форматы номерных знаков остальной Европы.

Таблица «страна -> правила». Правило — это:

    (регулярка, тип, категория, уверенность, название категории)

Номер перед проверкой очищается от пробелов, дефисов и точек, поэтому
регулярки пишутся без разделителей: «AB-12-CD» -> ``AB12CD``.

Источники: статьи «Vehicle registration plates of …» (en.wikipedia),
сводная «European vehicle registration plate» (раздел Common letter and
digit systems), а также сайты регистрационных ведомств.

Уверенность (confidence) — не «качество распознавания», а мера того,
насколько формат уникален. У Германии, Австрии и старых нидерландских
серий формат очень свободный, поэтому у них низкий вес: они не должны
перебивать более строгие страны.
"""

from ..common.plate_types import (
    TYPE_BUS,
    TYPE_CLASSIC,
    TYPE_CUSTOM,
    TYPE_DEALER,
    TYPE_DIPLOMATIC,
    TYPE_ELECTRIC,
    TYPE_MOPED,
    TYPE_MOTORCYCLE,
    TYPE_PASSENGER,
    TYPE_TAXI,
    TYPE_TEMPORARY,
    TYPE_TRAILER,
)

# Код страны -> человекочитаемое название.
COUNTRY_NAMES = {
    "AT": "Австрия",
    "BE": "Бельгия",
    "BG": "Болгария",
    "HR": "Хорватия",
    "CY": "Кипр",
    "CZ": "Чехия",
    "DK": "Дания",
    "FI": "Финляндия",
    "FR": "Франция",
    "DE": "Германия",
    "GR": "Греция",
    "HU": "Венгрия",
    "IE": "Ирландия",
    "IT": "Италия",
    "LU": "Люксембург",
    "MT": "Мальта",
    "NL": "Нидерланды",
    "NO": "Норвегия",
    "PT": "Португалия",
    "RO": "Румыния",
    "SK": "Словакия",
    "SI": "Словения",
    "ES": "Испания",
    "SE": "Швеция",
    "CH": "Швейцария",
    "GB": "Великобритания",
    "IS": "Исландия",
    "RS": "Сербия",
    "BA": "Босния и Герцеговина",
    "ME": "Черногория",
    "MK": "Северная Македония",
    "AL": "Албания",
    "MD": "Молдова",
    "UA": "Украина",
    "TR": "Турция",
    "AD": "Андорра",
    "MC": "Монако",
    "SM": "Сан-Марино",
    "LI": "Лихтенштейн",
    "GE": "Грузия",
    "AM": "Армения",
    "AZ": "Азербайджан",
    "PL": "Польша",
    "LT": "Литва",
    "LV": "Латвия",
    "EE": "Эстония",
    "XK": "Косово",
}

# Код на синей полосе -> код страны. Ключи отсортированы по длине
# в eu_strip, чтобы «EST» не путался с «E».
STRIP_CODES = {
    "A": "AT",
    "AL": "AL",
    "AND": "AD",
    "B": "BE",
    "BG": "BG",
    "BIH": "BA",
    "CH": "CH",
    "CY": "CY",
    "CZ": "CZ",
    "D": "DE",
    "DK": "DK",
    "E": "ES",
    "EST": "EE",
    "EE": "EE",
    "F": "FR",
    "FIN": "FI",
    "FL": "LI",
    "GB": "GB",
    "GE": "GE",
    "AM": "AM",
    "AZ": "AZ",
    "UK": "GB",
    "GR": "GR",
    "H": "HU",
    "HR": "HR",
    "I": "IT",
    "IRL": "IE",
    "IS": "IS",
    "L": "LU",
    "LT": "LT",
    "LV": "LV",
    "M": "MT",
    "MC": "MC",
    "MD": "MD",
    "MK": "MK",
    "MNE": "ME",
    "N": "NO",
    "NL": "NL",
    "P": "PT",
    "PL": "PL",
    "POL": "PL",
    "RO": "RO",
    "RSM": "SM",
    "S": "SE",
    "SK": "SK",
    "SLO": "SI",
    "SRB": "RS",
    "TR": "TR",
    "UA": "UA",
    "XK": "XK",
    "RKS": "XK",
}

# Общие куски для категорий.
_CAR = "Легковой / грузовой / автобус"


EUROPE_COUNTRIES = {
    # Австрия: код округа (1-2 буквы) + 2-5 цифр + необязательные буквы.
    "AT": {
        "rules": [
            (r"^[A-Z]{1,2}\d{2,5}[A-Z]{0,2}$", TYPE_PASSENGER, "CAR", 0.45, _CAR),
        ],
    },
    # Бельгия: 1-ABC-234 (с 2010), старые ABC-123 и 123-ABC.
    "BE": {
        "rules": [
            (r"^[1-9][A-Z]{3}\d{3}$", TYPE_PASSENGER, "CAR", 0.88, _CAR),
            (r"^[A-Z]{3}\d{3}$", TYPE_PASSENGER, "CAR-OLD", 0.70, "Старый формат (ABC-123)"),
            (r"^\d{3}[A-Z]{3}$", TYPE_PASSENGER, "CAR-OLD", 0.70, "Старый формат (123-ABC)"),
        ],
    },
    # Болгария: A[A] 0000 AA (буквы — пересечение латиницы и кириллицы).
    "BG": {
        "rules": [
            (r"^EA\d{4}[ABCEHKMOPTXY]{2}$", TYPE_ELECTRIC, "EV", 0.88, "Электромобиль (EA)"),
            (r"^[ABCEHKMOPTXY]{1,2}\d{4}[ABCEHKMOPTXY]{2}$", TYPE_PASSENGER, "CAR", 0.82, _CAR),
        ],
    },
    # Хорватия: MM 000-AA / MM 0000-AA / MM 0000-A.
    "HR": {
        "rules": [
            (r"^[A-Z]{2}\d{3,4}[A-Z]{2}$", TYPE_PASSENGER, "CAR", 0.78, _CAR),
            (r"^[A-Z]{2}\d{4}[A-Z]$", TYPE_PASSENGER, "CAR-SHORT", 0.72, "Короткая серия"),
        ],
    },
    # Кипр: AAA 000.
    "CY": {
        "rules": [
            (r"^[A-Z]{3}\d{3}$", TYPE_PASSENGER, "CAR", 0.72, _CAR),
            (r"^[A-Z]{3}\d{3}[A-Z]$", TYPE_TRAILER, "TRAILER", 0.70, "Прицеп"),
        ],
    },
    # Чехия: 1A2 3456, с 2009 бывают двубуквенные серии.
    "CZ": {
        "rules": [
            (r"^\d[A-Z]\d{5}$", TYPE_PASSENGER, "CAR", 0.82, _CAR),
            (r"^\d[A-Z]{2}\d{4}$", TYPE_PASSENGER, "CAR-2L", 0.80, _CAR),
            (r"^EL[A-Z]{2}\d{4}$", TYPE_ELECTRIC, "EV", 0.85, "Электромобиль (EL)"),
        ],
    },
    # Дания: AB 12 345 (у прицепов на цифру меньше).
    "DK": {
        "rules": [
            (r"^[A-Z]{2}\d{5}$", TYPE_PASSENGER, "CAR", 0.78, _CAR),
            (r"^[A-Z]{2}\d{4}$", TYPE_TRAILER, "TRAILER", 0.60, "Прицеп"),
        ],
    },
    # Финляндия: ABC-123.
    "FI": {
        "rules": [
            (r"^[A-Z]{3}\d{3}$", TYPE_PASSENGER, "CAR", 0.72, _CAR),
            (r"^[A-Z]{2}\d{3}$", TYPE_PASSENGER, "CAR-OLD", 0.55, "Старый формат"),
        ],
    },
    # Франция: AA-123-AA (SIV с 2009), старый 1234 AB 56.
    "FR": {
        "rules": [
            (r"^[A-Z]{2}\d{3}[A-Z]{2}$", TYPE_PASSENGER, "SIV", 0.85, _CAR),
            # Старая серия FNI: 1-4 цифры + 2-3 буквы + код департамента
            # (2 цифры, 2A/2B для Корсики или 3 цифры для заморских).
            (r"^\d{1,4}[A-Z]{2,3}\d{2}$", TYPE_PASSENGER, "SIV-OLD", 0.78, "Старый формат (1234 AB 56)"),
            (r"^\d{1,4}[A-Z]{2,3}(2A|2B|97[1-6])$", TYPE_PASSENGER, "SIV-OLD", 0.80, "Старый формат (заморский департамент)"),
        ],
    },
    # Германия: код города 1-3 буквы + 1-2 буквы/цифры + 1-4 цифры, максимум 8.
    "DE": {
        "rules": [
            (r"^[A-Z]{1,3}[A-Z]{0,2}\d{1,4}$", TYPE_PASSENGER, "CAR", 0.45, _CAR),
            (r"^[A-Z]{1,3}[A-Z]{0,2}\d{1,4}E$", TYPE_ELECTRIC, "EV", 0.55, "Электромобиль (E на конце)"),
        ],
    },
    # Греция: AAA-0000.
    "GR": {
        "rules": [
            (r"^[ABEZHIKMNOPTYX]{3}\d{4}$", TYPE_PASSENGER, "CAR", 0.82, _CAR),
            (r"^[ABEZHIKMNOPTYX]{2}\d{4}$", TYPE_PASSENGER, "CAR-OLD", 0.62, "Старый формат"),
        ],
    },
    # Венгрия: AAAA-000 (с 2022), старые AA 000 AA.
    "HU": {
        "rules": [
            (r"^[A-Z]{4}\d{3}$", TYPE_PASSENGER, "CAR", 0.82, _CAR),
            (r"^[A-Z]{2}\d{3}[A-Z]{2}$", TYPE_PASSENGER, "CAR-OLD", 0.60, "Старый формат (AA 000 AA)"),
        ],
    },
    # Ирландия: 181-D-12345 (год + графство + серия).
    "IE": {
        "rules": [
            (r"^\d{2,3}[A-Z]{1,2}\d{1,5}$", TYPE_PASSENGER, "CAR", 0.70, _CAR),
        ],
    },
    # Италия: AA 123 AA.
    "IT": {
        "rules": [
            (r"^[A-Z]{2}\d{3}[A-Z]{2}$", TYPE_PASSENGER, "CAR", 0.85, _CAR),
        ],
    },
    # Люксембург: AB 1234, реже AB 123 / 12345.
    "LU": {
        "rules": [
            (r"^[A-Z]{2}\d{4}$", TYPE_PASSENGER, "CAR", 0.75, _CAR),
            (r"^[A-Z]{2}\d{3}$", TYPE_PASSENGER, "CAR-OLD", 0.60, "Старый формат (AB 123)"),
            (r"^[A-Z]\d{4}$", TYPE_PASSENGER, "CAR-OLD", 0.50, "Старый формат (A 1234)"),
        ],
    },
    # Мальта: ABC 123 + служебные серии.
    "MT": {
        "rules": [
            (r"^TAXI\d{3}[MG]$", TYPE_TAXI, "TAXI", 0.92, "Такси"),
            (r"^TR\d{4}$", TYPE_TRAILER, "TRAILER", 0.80, "Прицеп"),
            (r"^BUS\d{3}$", TYPE_BUS, "BUS", 0.85, "Автобус"),
            (r"^[A-Z]{3}\d{3}$", TYPE_PASSENGER, "CAR", 0.72, _CAR),
            (r"^[A-Z]{2}[KQ]\d{3}$", TYPE_CUSTOM, "RENTAL", 0.55, "Прокат / лизинг"),
        ],
    },
    # Нидерланды: нынешняя серия ABC-12-D и старые «сайдкоды».
    "NL": {
        "rules": [
            # Все 12 «сайдкодов» RDW: XX-999-X, X-999-XX, XXX-99-X, X-99-XXX,
            # 99-XXX-9, 9-XXX-99, XX-99-XX, XX-XX-99, 99-XX-XX, 99-XX-99,
            # XX-99-99, 99-99-XX.
            (r"^[A-Z]{2}\d{3}[A-Z]$", TYPE_PASSENGER, "SIDECODE-9", 0.80, _CAR),
            (r"^[A-Z]\d{3}[A-Z]{2}$", TYPE_PASSENGER, "SIDECODE-10", 0.78, _CAR),
            (r"^[A-Z]{3}\d{2}[A-Z]$", TYPE_PASSENGER, "SIDECODE-11", 0.80, _CAR),
            (r"^[A-Z]\d{2}[A-Z]{3}$", TYPE_PASSENGER, "SIDECODE-12", 0.78, _CAR),
            (r"^\d{2}[A-Z]{3}\d$", TYPE_PASSENGER, "SIDECODE-7", 0.76, _CAR),
            (r"^\d[A-Z]{3}\d{2}$", TYPE_PASSENGER, "SIDECODE-8", 0.76, _CAR),
            (r"^[A-Z]{2}\d{2}[A-Z]{2}$", TYPE_PASSENGER, "SIDECODE-4", 0.72, _CAR),
            (r"^[A-Z]{4}\d{2}$", TYPE_PASSENGER, "SIDECODE-5", 0.72, _CAR),
            (r"^\d{2}[A-Z]{4}$", TYPE_PASSENGER, "SIDECODE-6", 0.72, _CAR),
            (r"^\d{2}[A-Z]{2}\d{2}$", TYPE_PASSENGER, "SIDECODE-3", 0.70, _CAR),
            (r"^[A-Z]{2}\d{4}$", TYPE_PASSENGER, "SIDECODE-1", 0.70, _CAR),
            (r"^\d{4}[A-Z]{2}$", TYPE_PASSENGER, "SIDECODE-2", 0.70, _CAR),
        ],
    },
    # Норвегия: AB 12345 (у прицепов AB 1234).
    "NO": {
        "rules": [
            (r"^(EL|EK|EV|EB|EC|ED|EE|EF|EH|EJ|EN|EP|ER)\d{5}$", TYPE_ELECTRIC, "EV", 0.85, "Электромобиль"),
            (r"^[A-Z]{2}\d{5}$", TYPE_PASSENGER, "CAR", 0.78, _CAR),
            (r"^[A-Z]{2}\d{4}$", TYPE_TRAILER, "TRAILER", 0.58, "Прицеп"),
        ],
    },
    # Португалия: три серии по две группы.
    "PT": {
        "rules": [
            (r"^[A-Z]{2}\d{2}[A-Z]{2}$", TYPE_PASSENGER, "CAR-2020", 0.80, _CAR),
            (r"^\d{2}[A-Z]{2}\d{2}$", TYPE_PASSENGER, "CAR-2005", 0.78, _CAR),
            (r"^[A-Z]{2}\d{2}\d{2}$", TYPE_PASSENGER, "CAR-1998", 0.72, _CAR),
        ],
    },
    # Румыния: AB 12 CDE, в Бухаресте B 123 AAA.
    "RO": {
        "rules": [
            (r"^[A-Z]{1,2}\d{2,3}[A-Z]{3}$", TYPE_PASSENGER, "CAR", 0.80, _CAR),
        ],
    },
    # Словакия: AB 123 CD (с 2023).
    "SK": {
        "rules": [
            (r"^[A-Z]{2}\d{3}[A-Z]{2}$", TYPE_PASSENGER, "CAR", 0.85, _CAR),
        ],
    },
    # Словения: MM 000-AA и ещё три варианта.
    "SI": {
        "rules": [
            (r"^[A-Z]{2}\d{3}[A-Z]{2}$", TYPE_PASSENGER, "CAR", 0.75, _CAR),
            (r"^[A-Z]{2}\d{2}[A-Z]{3}$", TYPE_PASSENGER, "CAR-2", 0.70, "Вариант MM 00-AAA"),
            (r"^[A-Z]{2}[A-Z]{2}\d{3}$", TYPE_PASSENGER, "CAR-3", 0.70, "Вариант MM AA-000"),
            (r"^[A-Z]{2}[A-Z]\d{2}[A-Z]$", TYPE_PASSENGER, "CAR-4", 0.66, "Вариант MM A0-00A"),
            (r"^P\d{3,4}$", TYPE_PASSENGER, "POLICE", 0.80, "Милиция (P)"),
        ],
    },
    # Испания: 0000 BBB.
    "ES": {
        "rules": [
            (r"^\d{4}[A-Z]{3}$", TYPE_PASSENGER, "CAR", 0.85, _CAR),
        ],
    },
    # Швеция: ABC 123 и ABC 12A.
    "SE": {
        "rules": [
            (r"^[A-Z]{3}\d{3}$", TYPE_PASSENGER, "CAR", 0.78, _CAR),
            (r"^[A-Z]{3}\d{2}[A-Z]$", TYPE_PASSENGER, "CAR-2019", 0.75, _CAR),
        ],
    },
    # Швейцария: кантон (2 буквы) + до 6 цифр.
    "CH": {
        "rules": [
            (r"^[A-Z]{2}\d{1,6}$", TYPE_PASSENGER, "CAR", 0.72, _CAR),
            (r"^[A-Z]{2}\d{1,5}[A-Z]$", TYPE_PASSENGER, "CAR-LETTER", 0.60, "Серия с буквой"),
        ],
    },
    # Великобритания: AA11 AAA, старые A123 AAA и AAA 123A.
    "GB": {
        "rules": [
            (r"^[A-Z]{2}\d{2}[A-Z]{3}$", TYPE_PASSENGER, "CAR-2001", 0.85, _CAR),
            (r"^[A-Z]\d{1,3}[A-Z]{3}$", TYPE_PASSENGER, "CAR-1983", 0.72, "Старый формат (A123 AAA)"),
            (r"^[A-Z]{3}\d{1,4}[A-Z]$", TYPE_PASSENGER, "CAR-1963", 0.70, "Старый формат (AAA 123A)"),
        ],
    },
    # Исландия: ABC 12 (с 2007), старые AB 123.
    "IS": {
        "rules": [
            (r"^[A-Z]{3}\d{2}$", TYPE_PASSENGER, "CAR", 0.72, _CAR),
            (r"^[A-Z]{2}\d{3}$", TYPE_PASSENGER, "CAR-OLD", 0.62, "Старый формат (AB 123)"),
        ],
    },
    # Сербия: MM 123-AB, MM 1234-AB, такси MM 123 TX.
    "RS": {
        "rules": [
            (r"^[A-Z]{2}\d{3,5}TX$", TYPE_TAXI, "TAXI", 0.90, "Такси"),
            (r"^[A-Z]{2}\d{3,4}[A-Z]{2}$", TYPE_PASSENGER, "CAR", 0.80, _CAR),
        ],
    },
    # Босния и Герцеговина: A12-B-345 (новый), старый MM 123-AB.
    "BA": {
        "rules": [
            (r"^[A-Z]\d{2}[A-Z]\d{3}$", TYPE_PASSENGER, "CAR-2021", 0.80, _CAR),
            (r"^[A-Z]{2}\d{3,4}[A-Z]{2}$", TYPE_PASSENGER, "CAR-OLD", 0.62, "Старый формат"),
        ],
    },
    # Черногория: MM AB 123; старый MM 12-34.
    "ME": {
        "rules": [
            (r"^[A-Z]{2}[A-Z]{2}\d{3}$", TYPE_PASSENGER, "CAR", 0.78, _CAR),
        ],
    },
    # Северная Македония: MM 1234 AB.
    "MK": {
        "rules": [
            (r"^[A-Z]{2}\d{3,4}[A-Z]{2}$", TYPE_PASSENGER, "CAR", 0.78, _CAR),
        ],
    },
    # Албания: AB 123 CD.
    "AL": {
        "rules": [
            (r"^[A-Z]{2}\d{3}[A-Z]{2}$", TYPE_PASSENGER, "CAR", 0.82, _CAR),
        ],
    },
    # Молдова: ABC 123 (с 2014).
    "MD": {
        "rules": [
            (r"^[A-Z]{3}\d{3}$", TYPE_PASSENGER, "CAR", 0.72, _CAR),
        ],
    },
    # Украина: AA 1234 BB.
    "UA": {
        "rules": [
            (r"^[ABCEHIKMOPTXY]{2}\d{4}[ABCEHIKMOPTXY]{2}$", TYPE_PASSENGER, "CAR", 0.85, _CAR),
        ],
    },
    # Турция: 99 X 9999 / 99 XX 999 / 99 XXX 99 (провинция 01–81).
    "TR": {
        "rules": [
            (r"^(0[1-9]|[1-7]\d|8[01])[A-Z]{1,3}\d{2,5}$", TYPE_PASSENGER, "CAR", 0.80, _CAR),
        ],
    },
    # Андорра: A 1234.
    "AD": {
        "rules": [
            (r"^[A-Z]\d{4}$", TYPE_PASSENGER, "CAR", 0.60, _CAR),
        ],
    },
    # Монако: буква + 3–4 цифры либо 3 цифры + буква.
    "MC": {
        "rules": [
            (r"^[A-Z]\d{3,4}$", TYPE_PASSENGER, "CAR", 0.55, _CAR),
            (r"^\d{3}[A-Z]$", TYPE_PASSENGER, "CAR-2", 0.55, _CAR),
        ],
    },
    # Сан-Марино: буква + до 4 цифр.
    "SM": {
        "rules": [
            (r"^[A-Z]\d{3,4}$", TYPE_PASSENGER, "CAR", 0.55, _CAR),
        ],
    },
    # Лихтенштейн: FL 12345.
    "LI": {
        "rules": [
            (r"^FL\d{1,5}$", TYPE_PASSENGER, "CAR", 0.92, _CAR),
        ],
    },
    # Грузия, Армения и Азербайджан живут в recognition/asia/formats.py:
    # у них нет евро-полосы, зато у большинства есть код региона, и их
    # правила проверяют его в регулярке. Здесь их дублировать нельзя —
    # один и тот же номер пошёл бы двумя разными путями.
    #
    # Косово: 01 234-AB.
    "XK": {
        "rules": [
            (r"^\d{2}\d{3}[A-Z]{2}$", TYPE_PASSENGER, "CAR", 0.78, _CAR),
        ],
    },
}

# Страны, у которых есть отдельный «богатый» классификатор.
DEDICATED_COUNTRIES = ("PL", "LT", "LV", "EE")
