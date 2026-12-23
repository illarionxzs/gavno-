"""Классификатор польских номеров (PL).

Форматы взяты из описания польских знаков (акт 2000 г. + поправка
Мининфраструктуры от 31.08.2022):

    легковые/грузовые/автобусы : XY 12345, XY 1234J, XY 123JK, XY 1J345,
                                 XY 1JK45, XYZ J234, XYZ 12JK, XYZ 1J34,
                                 XYZ 12J4, XYZ 1JK4, XYZ JK34, XYZ 12345,
                                 XYZ 1234J, XYZ 123JK
    мото/мопеды/сельхозтехника : XY 1234, XY 123J, XY 1J34, XY 12J4,
                                 XY 12JK, XY JK12, XYZ J234, XYZ 12JK,
                                 XYZ 1J34, XYZ 12J4, XYZ 1JK4, XYZ JK34,
                                 XYZ J23K, XYZ J2KL
    уменьшенные (US/JP)        : X 123, X 12J, X 1J2, X J12, X 1JK, X JK1, X J1K
    ретро (жёлтый фон)         : XY 12J, XY 123, XYZ 1J, XYZ 12, XYZ J1
    временные/экспортные (крас): X1 2345, X1 234J
    испытательные (красные)    : X1 234 B
    профессиональные (зелёные) : X12 34P56
    именные                    : X1 JKLMN
    дипломатические (синие)    : X 123456

X — воеводство, XY/XYZ — код повята. Буквы: все латинские, кроме Q;
в серии (после кода повята) не используются B, D, I, O, Z.
"""

import re

from .codes import POLAND_COUNTY_CODES
from ..common.plate_types import (
    TYPE_CLASSIC,
    TYPE_CUSTOM,
    TYPE_DIPLOMATIC,
    TYPE_ELECTRIC,
    TYPE_MOTORCYCLE,
    TYPE_PASSENGER,
    TYPE_PROFESSIONAL,
    TYPE_REDUCED,
    TYPE_TEMPORARY,
    TYPE_TESTING,
    clean_plate,
    make_result,
    unknown_result,
)

# Первая буква кода повята = воеводство (16 штук).
VOIVODESHIPS = {
    "B": "Подляское",
    "C": "Куявско-Поморское",
    "D": "Нижнесилезское",
    "E": "Лодзинское",
    "F": "Любушское",
    "G": "Поморское",
    "K": "Малопольское",
    "L": "Люблинское",
    "N": "Варминско-Мазурское",
    "O": "Опольское",
    "P": "Великопольское",
    "R": "Подкарпатское",
    "S": "Силезское",
    "T": "Свентокшиское",
    "W": "Мазовецкое",
    "Z": "Западно-Поморское",
    # Дополнительные первые буквы, введённые в 2022 году,
    # когда в воеводствах закончились серии.
    "A": "Мазовецкое",
    "I": "Силезское",
    "J": "Малопольское",
    "M": "Великопольское",
    "V": "Нижнесилезское",
    "X": "Поморское",
    "Y": "Подкарпатское",
}

# Все буквы, допустимые в коде повята (Q не используется в польских знаках).
PL_LETTERS = "ABCDEFGHIJKLMNOPRSTUVWXYZ"

# Буквы, допустимые в серии: без B, D, I, O, Z (похожи на цифры) и без Q.
SL = "ACEFGHJKLMNPRSTUVWXY"

# --- серии для 2-буквенного кода повята (ровно 5 символов) ---
CAR_SERIES_2 = [
    rf"\d{{5}}",             # 12345
    rf"\d{{4}}[{SL}]",       # 1234J
    rf"\d{{3}}[{SL}]{{2}}",  # 123JK
    rf"\d[{SL}]\d{{3}}",     # 1J345
    rf"\d[{SL}]{{2}}\d{{2}}",  # 1JK45
]

# --- серии для 3-буквенного кода повята (4-5 символов) ---
CAR_SERIES_3 = [
    rf"[{SL}]\d{{3}}",       # J234
    rf"\d{{2}}[{SL}]{{2}}",  # 12JK
    rf"[1-9][{SL}]\d{{2}}",  # 1J34 (первая цифра не 0)
    rf"\d{{2}}[{SL}][1-9]",  # 12J4 (последняя цифра не 0)
    rf"[1-9][{SL}]{{2}}[1-9]",  # 1JK4
    rf"[{SL}]{{2}}\d{{2}}",  # JK34
    rf"\d{{5}}",             # 12345
    rf"\d{{4}}[{SL}]",       # 1234J
    rf"\d{{3}}[{SL}]{{2}}",  # 123JK
]

# --- мото/сельхозтехника, 2-буквенный код повята (4 символа) ---
MOTO_SERIES_2 = [
    rf"\d{{4}}",             # 1234
    rf"\d{{3}}[{SL}]",       # 123J
    rf"[1-9][{SL}]\d{{2}}",  # 1J34
    rf"\d{{2}}[{SL}][1-9]",  # 12J4
    rf"\d{{2}}[{SL}]{{2}}",  # 12JK
    rf"[{SL}]{{2}}\d{{2}}",  # JK12
]

# --- мото/сельхозтехника, 3-буквенный код повята ---
MOTO_SERIES_3 = [
    rf"[{SL}]\d{{3}}",       # J234
    rf"\d{{2}}[{SL}]{{2}}",  # 12JK
    rf"[1-9][{SL}]\d{{2}}",  # 1J34
    rf"\d{{2}}[{SL}][1-9]",  # 12J4
    rf"[1-9][{SL}]{{2}}[1-9]",  # 1JK4
    rf"[{SL}]{{2}}\d{{2}}",  # JK34
    rf"[{SL}]\d{{2}}[{SL}]",  # J23K
    rf"[{SL}]\d[{SL}]{{2}}",  # J2KL
]

# --- уменьшенные знаки: воеводство + 3 символа ---
REDUCED_SERIES = [
    rf"\d{{3}}", rf"\d{{2}}[{SL}]", rf"\d[{SL}]\d", rf"[{SL}]\d{{2}}",
    rf"\d[{SL}]{{2}}", rf"[{SL}]{{2}}\d", rf"[{SL}]\d[{SL}]",
]

# --- ретро (жёлтый фон) ---
CLASSIC_2 = [rf"\d{{2}}[{SL}]", rf"\d{{3}}"]
CLASSIC_3 = [rf"\d[{SL}]", rf"\d{{2}}", rf"[{SL}]\d"]

# --- временные/испытательные (красный текст) ---
TEMP_SERIES = [rf"\d{{4}}", rf"\d{{3}}[{SL}]"]
TESTING_SERIES = [rf"\d{{3}}B"]
PROFESSIONAL_SERIES = [rf"\d{{2}}P\d{{2}}"]

# --- именные: буквы, потом цифры, не больше двух цифр в конце ---
CUSTOM_SERIES = rf"[{PL_LETTERS}]{{1,5}}\d{{0,2}}"

# Точные номера категорий (чтобы не путать с обычными знаками).
DIPLOMATIC = re.compile(rf"^([{PL_LETTERS}])(\d{{6}})$")
PROFESSIONAL = re.compile(rf"^([{PL_LETTERS}])(\d{{2}})({'|'.join(PROFESSIONAL_SERIES)})$")
TESTING = re.compile(rf"^([{PL_LETTERS}])(\d)({'|'.join(TESTING_SERIES)})$")
TEMPORARY = re.compile(rf"^([{PL_LETTERS}])(\d)({'|'.join(TEMP_SERIES)})$")
REDUCED = re.compile(rf"^([{PL_LETTERS}])({'|'.join(REDUCED_SERIES)})$")

COUNTY_2 = re.compile(rf"^([{PL_LETTERS}]{{2}})({'|'.join(CAR_SERIES_2)})$")
COUNTY_3 = re.compile(rf"^([{PL_LETTERS}]{{3}})({'|'.join(CAR_SERIES_3)})$")
MOTO_2 = re.compile(rf"^([{PL_LETTERS}]{{2}})({'|'.join(MOTO_SERIES_2)})$")
MOTO_3 = re.compile(rf"^([{PL_LETTERS}]{{3}})({'|'.join(MOTO_SERIES_3)})$")
CLASSIC_2_RE = re.compile(rf"^([{PL_LETTERS}]{{2}})({'|'.join(CLASSIC_2)})$")
CLASSIC_3_RE = re.compile(rf"^([{PL_LETTERS}]{{3}})({'|'.join(CLASSIC_3)})$")
CUSTOM = re.compile(rf"^([{PL_LETTERS}])(\d)({CUSTOM_SERIES})$")

# Одна и та же серия при 3-буквенном коде повята подходит и легковым,
# и мото: физически их различает только размер знака.
AMBIGUOUS_MOTO_3 = re.compile(rf"^({'|'.join(MOTO_SERIES_3)})$")


class PolandClassifier:
    def classify(
        self,
        number: str,
        country_code: str = "PL",
        plate_color: str = None,
        vehicle_type: str = None,
        **kwargs,
    ) -> dict:
        cleaned = clean_plate(number)

        if not cleaned:
            return unknown_result(number=cleaned, country="Польша", country_code="PL")

        # Первая буква всегда код воеводства — иначе это не польский знак.
        if cleaned[0] not in VOIVODESHIPS:
            return unknown_result(number=cleaned, country="Польша", country_code="PL")

        result = self._match(cleaned)

        if result is None:
            return unknown_result(number=cleaned, country="Польша", country_code="PL")

        # Зелёный фон (с 2020 г.) — электромобиль или водородный автомобиль.
        color = str(plate_color).lower()
        if color == "green" and result["type"] in (
            TYPE_PASSENGER,
            TYPE_MOTORCYCLE,
        ):
            result["type"] = TYPE_ELECTRIC
            result["category_name"] = "Электромобиль (зелёный фон)"
            result["confidence"] = min(1.0, result["confidence"] + 0.05)

        # Чёрный фон для Польши нехарактерен (это скорее эстонский A9/B2
        # или военный знак), поэтому слегка понижаем уверенность, но номер
        # не выбрасываем: снимок мог быть просто тёмным.
        if color == "black":
            result["confidence"] = max(0.4, result["confidence"] - 0.25)

        return result

    # ------------------------------------------------------------------

    def _match(self, cleaned):
        # 1. Дипломатические: X + 6 цифр (на практике всегда W)
        match = DIPLOMATIC.match(cleaned)
        if match:
            return self._build(
                cleaned, match.group(1), match.group(2)[:3],
                TYPE_DIPLOMATIC, "D", "Дипломатический (синий фон)", 0.95,
            )

        # 2. Профессиональные (тест-драйв): X12 34P56
        match = PROFESSIONAL.match(cleaned)
        if match:
            return self._build(
                cleaned, match.group(1), match.group(2) + match.group(3),
                TYPE_PROFESSIONAL, "P", "Профессиональный (зелёные буквы)", 0.90,
            )

        # 3. Испытательные: X1 234 B
        match = TESTING.match(cleaned)
        if match:
            return self._build(
                cleaned, match.group(1), match.group(2) + match.group(3),
                TYPE_TESTING, "T", "Испытательный (красный текст)", 0.80,
            )

        # 4. Временные/экспортные: X1 2345
        match = TEMPORARY.match(cleaned)
        if match:
            return self._build(
                cleaned, match.group(1), match.group(2) + match.group(3),
                TYPE_TEMPORARY, "W", "Временный / экспортный (красный текст)", 0.85,
            )

        # 5. Уменьшенные (US/JP): X 123
        match = REDUCED.match(cleaned)
        if match:
            return self._build(
                cleaned, match.group(1), match.group(2),
                TYPE_REDUCED, "R", "Уменьшенный (US/JP)", 0.80,
            )

        # 6. Легковые/грузовые/автобусы
        match = COUNTY_2.match(cleaned)
        if match and match.group(1) in POLAND_COUNTY_CODES:
            county = match.group(1)
            return self._build(
                cleaned, county[0], county,
                TYPE_PASSENGER, "C", "Легковой / грузовой / автобус", 0.85,
            )

        match = COUNTY_3.match(cleaned)
        if match and match.group(1) in POLAND_COUNTY_CODES:
            county, series = match.group(1), match.group(2)
            result = self._build(
                cleaned, county[0], county,
                TYPE_PASSENGER, "C", "Легковой / грузовой / автобус", 0.85,
            )
            if AMBIGUOUS_MOTO_3.match(series):
                result["ambiguous_category"] = True
                result["category_alt"] = TYPE_MOTORCYCLE
            return result

        # 7. Мото / мопеды / сельхозтехника
        match = MOTO_2.match(cleaned)
        if match and match.group(1) in POLAND_COUNTY_CODES:
            county = match.group(1)
            return self._build(
                cleaned, county[0], county,
                TYPE_MOTORCYCLE, "M", "Мотоцикл / мопед / сельхозтехника", 0.62,
            )

        match = MOTO_3.match(cleaned)
        if match and match.group(1) in POLAND_COUNTY_CODES:
            county = match.group(1)
            return self._build(
                cleaned, county[0], county,
                TYPE_MOTORCYCLE, "M", "Мотоцикл / мопед / сельхозтехника", 0.62,
            )

        # 8. Ретро (жёлтый фон)
        match = CLASSIC_2_RE.match(cleaned) or CLASSIC_3_RE.match(cleaned)
        if match and match.group(1) in POLAND_COUNTY_CODES:
            county = match.group(1)
            return self._build(
                cleaned, county[0], county,
                TYPE_CLASSIC, "Y", "Ретро / олдтаймер (жёлтый фон)", 0.72,
            )

        # 9. Именные: X1 JKLMN
        match = CUSTOM.match(cleaned)
        if match and 5 <= len(cleaned) <= 7 and 3 <= len(match.group(3)) <= 5:
            return self._build(
                cleaned, match.group(1), match.group(2),
                TYPE_CUSTOM, "I", "Именной (custom)", 0.50,
            )

        return None

    # ------------------------------------------------------------------

    @staticmethod
    def _build(number, voivodeship_letter, county_code, plate_type, category, category_name, confidence):
        return make_result(
            number=number,
            country="Польша",
            country_code="PL",
            plate_type=plate_type,
            region_code=voivodeship_letter,
            region=VOIVODESHIPS.get(voivodeship_letter),
            category=category,
            category_name=category_name,
            confidence=confidence,
            county_code=county_code,
        )
