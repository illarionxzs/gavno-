"""Классификатор эстонских номеров (EE).

У Эстонии 18 категорий знаков (постановление № 49 от 21.06.2011,
«Types of plates»):

    A1  : 123 ABC   — легковые/грузовые/автобусы и прицепы (основной);
    A2  : произвольный, до 9 символов (≥1 буква и ≥1 цифра);
    A3  : 12 ABC    — уменьшенный (обычно авто из США);
    A4  : CD/AT + 4 цифры   — дипломатические (синий фон);
    A5  : CMD + 3 цифры     — главы миссий;
    A6  : CD/AT + 3 цифры   — дипломатические уменьшенные;
    A7  : CMD + 2 цифры     — главы миссий, уменьшенные;
    A8  : PROOV + 4 цифры   — дилерские/тестовые;
    A9  : 1 буква + 3 цифры — ретро/олдтаймер (чёрный фон);
    A10 : SP0 + 3 цифры     — спортивные (красный фон);
    B1  : 12 AB             — мотоциклы, квадроциклы, снегоходы;
    B2  : 1 буква + 3 цифры — ретро-мото (как A9, различаются только фоном);
    B3  : 123 A             — мопеды (зелёный фон);
    D1  : AB + 4 цифры      — транзитные (красный текст);
    D2  : AB + 3 цифры      — транзитные для мото/тракторов;
    E1  : AB + 4 цифры      — тракторы и спецтехника (двухстрочные).

Регион: до 2019 года первая буква означала бюро ARK (B/M — Харьюмаа,
T — Тартумаа и т.д.), с августа 2019 серии выдаются случайно, поэтому
region у EE не заполняется — иначе в БД поехали бы неверные регионы.
"""

import re

from ..common.plate_types import (
    TYPE_CLASSIC,
    TYPE_DEALER,
    TYPE_DIPLOMATIC,
    TYPE_MOPED,
    TYPE_MOTORCYCLE,
    TYPE_PASSENGER,
    TYPE_RACING,
    TYPE_REDUCED,
    TYPE_TRANSIT,
    TYPE_TRACTOR,
    clean_plate,
    make_result,
    unknown_result,
)

RULES = [
    # (тип, категория, regex, confidence, название)
    (TYPE_DEALER, "A8", r"^PROOV\d{4}$", 0.95, "Дилерский / тестовый (PROOV)"),
    (TYPE_DIPLOMATIC, "A5/A7", r"^CMD\d{2,3}$", 0.95, "Дипломатический (глава миссии)"),
    (TYPE_DIPLOMATIC, "A4/A6", r"^(CD|AT)\d{3,4}$", 0.92, "Дипломатический (CD/AT)"),
    (TYPE_RACING, "A10", r"^SP0\d{3}$", 0.95, "Спортивный (SP)"),
    (TYPE_MOPED, "B3", r"^\d{3}[A-Z]$", 0.82, "Мопед (зелёный фон)"),
    (TYPE_PASSENGER, "A1", r"^\d{3}[A-Z]{3}$", 0.85, "Легковой / грузовой / автобус (A1)"),
    (TYPE_REDUCED, "A3", r"^\d{2}[A-Z]{3}$", 0.80, "Уменьшенный (A3)"),
    (TYPE_MOTORCYCLE, "B1", r"^\d{2}[A-Z]{2}$", 0.78, "Мотоцикл / квадроцикл / снегоход (B1)"),
    (TYPE_CLASSIC, "A9/B2", r"^[A-Z]\d{3}$", 0.62, "Ретро / олдтаймер (A9/B2)"),
    (TYPE_TRANSIT, "D1/E1", r"^[A-Z]{2}\d{4}$", 0.60, "Транзитный / трактор (D1/E1)"),
    (TYPE_TRANSIT, "D2", r"^[A-Z]{2}\d{3}$", 0.55, "Транзитный для мото/тракторов (D2)"),
]

COMPILED = [
    (plate_type, category, re.compile(pattern), confidence, name)
    for plate_type, category, pattern, confidence, name in RULES
]


class EstoniaClassifier:
    def classify(
        self,
        number: str,
        country_code: str = "EE",
        plate_color: str = None,
        vehicle_type: str = None,
        **kwargs,
    ) -> dict:
        cleaned = clean_plate(number)

        if not cleaned:
            return unknown_result(number=cleaned, country="Эстония", country_code="EE")

        color = str(plate_color).lower() if plate_color else ""

        for plate_type, category, pattern, confidence, name in COMPILED:
            if not pattern.match(cleaned):
                continue

            # Цвет фона уточняет категорию: красный — транзит, синий — дипломат,
            # зелёный — мопед, чёрный — ретро.
            if plate_type == TYPE_TRANSIT and color == "red":
                confidence = max(confidence, 0.88)
            elif plate_type == TYPE_CLASSIC:
                # A9/B2 — чёрный фон с белыми символами;
                # на белом фоне это почти наверняка чужая серия.
                if color == "black":
                    confidence = max(confidence, 0.92)
                elif color == "white":
                    confidence = min(confidence, 0.45)
            elif plate_type == TYPE_MOPED and color == "green":
                confidence = max(confidence, 0.90)
            elif plate_type == TYPE_DIPLOMATIC and color in ("blue", "black"):
                confidence = max(confidence, 0.95)

            return make_result(
                number=cleaned,
                country="Эстония",
                country_code="EE",
                plate_type=plate_type,
                region_code=None,
                region=None,
                category=category,
                category_name=name,
                confidence=confidence,
            )

        return unknown_result(number=cleaned, country="Эстония", country_code="EE")
