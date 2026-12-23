"""Классификатор литовских номеров (LT).

Форматы AB «Regitra» (regitra.lt, «Types of vehicle registration number
license plates»):

    легковые/грузовые/автобусы : ABC 123
    прицепы/полуприцепы        : AB 123
    мотоциклы                  : 123 AB
    мопеды                     : 12 ABC
    тяжёлые квадрициклы        : AB 12
    электромобили/гибриды      : E A 1234   (EV, EA, EB, EC, ...)
    временные/транзитные       : 1234 AB   (для мото — 1234 A)
    дилерские (с 04.2018)      : P 12345   (до — P/R 1234 12)
    такси                      : T 12345
    военные (с 11.2008)        : LK 123 A
    ретро (с 01.07.2014)       : H 12345   (для мото — H 1234)
    сельхозтехника             : A 123 B / A 1234 B
    дипломатические            : 01 3 123  (страна, статус, номер)

Регион в номере не кодируется: привязка второго символа к уезду
отменена в 2004 году, поэтому region у LT всегда None — это не ошибка.
"""

import re

from ..common.plate_types import (
    TYPE_AGRICULTURAL,
    TYPE_DEALER,
    TYPE_DIPLOMATIC,
    TYPE_ELECTRIC,
    TYPE_MOPED,
    TYPE_MOTORCYCLE,
    TYPE_PASSENGER,
    TYPE_QUADRICYCLE,
    TYPE_TAXI,
    TYPE_TEMPORARY,
    TYPE_TRAILER,
    TYPE_MILITARY,
    TYPE_OLD,
    clean_plate,
    make_result,
    unknown_result,
)

# Коды дипломатических представительств (первые две цифры).
DIPLOMATIC_CODES = {
    "01": "Швеция", "02": "Германия", "03": "Франция", "04": "Латвия",
    "05": "Дания", "06": "Канада", "07": "Великобритания", "08": "Италия",
    "09": "Норвегия", "10": "Финляндия", "11": "Ватикан", "12": "Турция",
    "13": "Чехия", "14": "США", "15": "Китай", "16": "Польша",
    "18": "Эстония", "19": "Россия", "20": "Россия (генконсульство, Клайпеда)",
    "21": "Румыния", "22": "Украина", "23": "Беларусь", "24": "Казахстан",
    "25": "Грузия", "26": "Япония", "28": "Бельгия (Flanders Investment)",
    "29": "Нидерланды", "30": "Венгрия", "31": "Испания",
    "32": "Мальтийский орден", "33": "Греция", "34": "Ирландия",
    "36": "Молдова", "37": "Азербайджан", "39": "Армения", "40": "Хорватия",
    "41": "Израиль", "42": "Нигерия", "43": "Индия", "60": "Тайвань",
    "80": "Северный совет", "81": "Всемирный банк", "82": "ЕБРР",
    "83": "ВОЗ", "84": "ПРООН", "85": "МОМ", "86": "Еврокомиссия",
    "87": "ООН", "88": "EIGE", "89": "NATO Energy Security CoE",
    "90": "NATO Force Integration Unit", "91": "Европейский инвестбанк",
}

# Статус дипломатического авто (третья цифра).
DIPLOMATIC_STATUS = {
    "1": "глава миссии",
    "2": "автомобиль посольства",
    "3": "дипломатический персонал",
    "4": "административно-технический персонал",
}

RULES = [
    # (тип, категория, regex, confidence, название категории)
    (TYPE_MILITARY, "MIL", r"^LK\d{3}[A-Z]$", 0.95, "Вооружённые силы Литвы"),
    (TYPE_ELECTRIC, "E", r"^E[A-Z]\d{4}$", 0.92, "Электромобиль / гибрид (EV, EA, EB, ...)"),
    (TYPE_TAXI, "TAXI", r"^T\d{5}$", 0.92, "Такси"),
    (TYPE_DEALER, "TRADE", r"^P\d{5}$", 0.90, "Дилерский / торговый"),
    (TYPE_DEALER, "TRADE", r"^[PR]\d{6}$", 0.80, "Дилерский / торговый (старый формат)"),
    (TYPE_OLD, "VINTAGE", r"^H\d{4,5}$", 0.88, "Ретро / олдтаймер"),
    (TYPE_TEMPORARY, "TEMP", r"^\d{4}[A-Z]$", 0.72, "Транзитный (мото)"),
    (TYPE_TEMPORARY, "TEMP", r"^\d{4}[A-Z]{2}$", 0.78, "Транзитный / временный"),
    (TYPE_MOPED, "MOPED", r"^\d{2}[A-Z]{3}$", 0.82, "Мопед"),
    (TYPE_MOTORCYCLE, "MOTO", r"^\d{3}[A-Z]{2}$", 0.85, "Мотоцикл"),
    (TYPE_QUADRICYCLE, "QUAD", r"^[A-Z]{2}\d{2}$", 0.78, "Тяжёлый квадрицикл"),
    (TYPE_TRAILER, "TRAILER", r"^[A-Z]{2}\d{3}$", 0.82, "Прицеп / полуприцеп"),
    (TYPE_PASSENGER, "CAR", r"^[A-Z]{3}\d{3}$", 0.85, "Легковой / грузовой / автобус"),
    (TYPE_AGRICULTURAL, "AGRI", r"^[A-Z]\d{3,4}[A-Z]$", 0.80, "Сельхозтехника / трактор"),
]

COMPILED = [
    (plate_type, category, re.compile(pattern), confidence, name)
    for plate_type, category, pattern, confidence, name in RULES
]

DIPLOMATIC = re.compile(r"^(\d{2})([1-4])(\d{2,3})$")


class LithuaniaClassifier:
    def classify(
        self,
        number: str,
        country_code: str = "LT",
        plate_color: str = None,
        vehicle_type: str = None,
        **kwargs,
    ) -> dict:
        cleaned = clean_plate(number)

        if not cleaned:
            return unknown_result(number=cleaned, country="Литва", country_code="LT")

        # Дипломатические: 01 3 123 — проверяем первыми, чтобы шестизначные
        # номера не улетели в «временные»/«сельхоз».
        match = DIPLOMATIC.match(cleaned)
        if match:
            mission = DIPLOMATIC_CODES.get(match.group(1))
            if mission:
                result = make_result(
                    number=cleaned,
                    country="Литва",
                    country_code="LT",
                    plate_type=TYPE_DIPLOMATIC,
                    region_code=None,
                    region=None,
                    category="CD",
                    category_name="Дипломатический (зелёный фон)",
                    confidence=0.92,
                    mission=mission,
                    mission_status=DIPLOMATIC_STATUS.get(match.group(2)),
                )
                return result

        for plate_type, category, pattern, confidence, name in COMPILED:
            if pattern.match(cleaned):
                return make_result(
                    number=cleaned,
                    country="Литва",
                    country_code="LT",
                    plate_type=plate_type,
                    region_code=None,
                    region=None,
                    category=category,
                    category_name=name,
                    confidence=confidence,
                )

        return unknown_result(number=cleaned, country="Литва", country_code="LT")
