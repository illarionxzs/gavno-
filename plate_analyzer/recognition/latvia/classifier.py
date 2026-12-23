"""Классификатор латвийских номеров (LV).

Форматы CSDD:

    обычные            : AB-1234 (две буквы + 1–4 цифры, чем старее — тем
                         меньше цифр: AB-12, AB-123, AB-1234);
    такси (жёлтый фон) : TX-1234, после исчерпания — TQ-xxxx;
    прицепы            : A-1234, а с 2020-х ещё A-123B (буква + 3 цифры + буква);
    мотоциклы          : серии TA/TB/TC... (формат как у обычных);
    электромобили      : две буквы + 4 цифры, символы светло-синие;
    дипломатические    : CD-1234 (красный фон), реже одна C;
    армия              : LA-xxxx;
    ретро              : VS-xxxx;
    именные            : 2–8 произвольных символов.

Регион в латвийском номере не кодируется, поэтому region у LV всегда None.
"""

import re

from ..common.plate_types import (
    TYPE_CUSTOM,
    TYPE_DIPLOMATIC,
    TYPE_MILITARY,
    TYPE_MOTORCYCLE,
    TYPE_PASSENGER,
    TYPE_TAXI,
    TYPE_TRAILER,
    TYPE_OLD,
    clean_plate,
    make_result,
    unknown_result,
)

# Серии, закреплённые за мотоциклами.
MOTO_PREFIXES = {"TA", "TB", "TC", "TD", "TE", "TF", "TG", "TH", "TI", "TJ", "TK", "TL", "TM"}

DIPLOMATIC = re.compile(r"^CD(\d{1,4})$")
C_DIPLOMATIC = re.compile(r"^C(\d{4})$")
TAXI = re.compile(r"^T[QX](\d{1,4})$")
MILITARY = re.compile(r"^LA(\d{1,4})$")
VINTAGE = re.compile(r"^VS(\d{1,4})$")
TRAILER_1 = re.compile(r"^([A-Z])(\d{3})([A-Z])$")
TRAILER_2 = re.compile(r"^([A-Z])(\d{4})$")
PASSENGER = re.compile(r"^([A-Z]{2})(\d{1,4})$")
CUSTOM = re.compile(r"^[A-Z0-9]{2,8}$")


class LatviaClassifier:
    def classify(
        self,
        number: str,
        country_code: str = "LV",
        plate_color: str = None,
        vehicle_type: str = None,
        **kwargs,
    ) -> dict:
        cleaned = clean_plate(number)

        if not cleaned:
            return unknown_result(number=cleaned, country="Латвия", country_code="LV")

        color = str(plate_color).lower() if plate_color else ""

        # 1. Дипломатические (CD / C + цифры, красный фон)
        match = DIPLOMATIC.match(cleaned) or C_DIPLOMATIC.match(cleaned)
        if match:
            category_name = (
                "Дипломатический (одна C)"
                if cleaned.startswith("C") and not cleaned.startswith("CD")
                else "Дипломатический (красный фон)"
            )
            return make_result(
                number=cleaned,
                country="Латвия",
                country_code="LV",
                plate_type=TYPE_DIPLOMATIC,
                region_code=None,
                region=None,
                category="CD",
                category_name=category_name,
                confidence=0.92 if color != "red" else 0.96,
            )

        # 2. Такси (TX/TQ, жёлтый фон)
        match = TAXI.match(cleaned)
        if match:
            return make_result(
                number=cleaned,
                country="Латвия",
                country_code="LV",
                plate_type=TYPE_TAXI,
                region_code=None,
                region=None,
                category="TAXI",
                category_name="Такси (жёлтый фон)",
                confidence=0.93 if color == "yellow" else 0.88,
            )

        # 3. Армия и ретро
        match = MILITARY.match(cleaned)
        if match:
            return self._plain(cleaned, TYPE_MILITARY, "MIL", "Латвийская армия (LA)", 0.90)

        match = VINTAGE.match(cleaned)
        if match:
            return self._plain(cleaned, TYPE_OLD, "VINTAGE", "Ретро / олдтаймер (VS)", 0.90)

        # 4. Прицепы: A-123B (новый) и A-1234
        match = TRAILER_1.match(cleaned)
        if match:
            return self._plain(cleaned, TYPE_TRAILER, "TRAILER", "Прицеп / полуприцеп", 0.82)

        match = TRAILER_2.match(cleaned)
        if match:
            return self._plain(cleaned, TYPE_TRAILER, "TRAILER", "Прицеп / полуприцеп", 0.80)

        # 5. Обычные номера: AB-1234 / AB-123 / AB-12
        match = PASSENGER.match(cleaned)
        if match:
            prefix, digits = match.group(1), match.group(2)

            confidence = {4: 0.78, 3: 0.55, 2: 0.40, 1: 0.30}[len(digits)]

            if prefix in MOTO_PREFIXES and len(digits) == 4:
                result = self._plain(
                    cleaned, TYPE_MOTORCYCLE, "MOTO",
                    "Мотоцикл (серия TA/TB/TC...)", 0.60,
                )
                result["ambiguous_category"] = True
                result["category_alt"] = TYPE_PASSENGER
                return result

            return self._plain(
                cleaned, TYPE_PASSENGER, "CAR",
                "Легковой / грузовой / автобус", confidence,
            )

        # 6. Именные: 2–8 символов, буквы и цифры вперемешку.
        #    Ставим самый низкий confidence, чтобы не перебивать другие страны.
        if CUSTOM.match(cleaned) and len(cleaned) >= 3:
            return self._plain(cleaned, TYPE_CUSTOM, "CUSTOM", "Именной (personalized)", 0.30)

        return unknown_result(number=cleaned, country="Латвия", country_code="LV")

    @staticmethod
    def _plain(number, plate_type, category, category_name, confidence):
        return make_result(
            number=number,
            country="Латвия",
            country_code="LV",
            plate_type=plate_type,
            region_code=None,
            region=None,
            category=category,
            category_name=category_name,
            confidence=confidence,
        )
