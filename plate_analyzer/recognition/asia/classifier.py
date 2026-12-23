"""Классификатор номеров Закавказья и Средней Азии.

Работает по таблице из ``formats.py`` и, в отличие от европейского
классификатора, умеет доставать код региона: если в регулярке есть
группа, она трактуется как код региона и превращается в название
(``region_name``). Контракт результата тот же, что у остальных
классификаторов проекта.
"""

import re

from ..common.plate_types import (
    TYPE_ELECTRIC,
    TYPE_PASSENGER,
    clean_plate,
    make_result,
    unknown_result,
)
from .formats import ASIA_COUNTRIES
from .regions import COUNTRY_NAMES, region_name

# Предкомпилированные правила: код страны -> [(regex, тип, категория, вес, имя)]
COMPILED = {
    code: [
        (re.compile(pattern), plate_type, category, confidence, name)
        for pattern, plate_type, category, confidence, name in data["rules"]
    ]
    for code, data in ASIA_COUNTRIES.items()
}

# Страны, у которых регулярка заканчивается группой кода региона.
# У Армении (служебные) код региона стоит в середине строки, поэтому
# берём именно последнюю группу — она и есть региональная.
REGION_ON_TAIL = {"AM", "AZ", "KZ", "KG", "TJ", "TM", "UZ"}


class AsiaClassifier:
    """Классификатор «Закавказье + Средняя Азия»."""

    def __init__(self, countries=None):
        self.countries = set(countries) if countries else None

    # ------------------------------------------------------------------

    def matches(self, number, plate_color=None):
        """Все подходящие страны, отсортированные по уверенности."""
        cleaned = clean_plate(number)

        if not cleaned:
            return []

        color = str(plate_color).lower() if plate_color else ""
        results = []

        for code, rules in COMPILED.items():
            if self.countries is not None and code not in self.countries:
                continue

            for pattern, plate_type, category, confidence, name in rules:
                match = pattern.match(cleaned)

                if not match:
                    continue

                region_code = None
                if code in REGION_ON_TAIL and pattern.groups:
                    # Берём последнюю непустую группу: у Грузии первая
                    # группа «T[RGE]» — это транзитная серия, а не регион.
                    for number in range(pattern.groups, 0, -1):
                        value = match.group(number)
                        if value:
                            region_code = value
                            break

                result = self._build(
                    cleaned,
                    code,
                    plate_type,
                    category,
                    name,
                    confidence,
                    region_code=region_code,
                )

                # Зелёный фон — электромобиль/гибрид, как и в Европе.
                if color == "green" and plate_type == TYPE_PASSENGER:
                    result["type"] = TYPE_ELECTRIC
                    result["category_name"] = "Электромобиль (зелёный фон)"
                    result["confidence"] = min(1.0, result["confidence"] + 0.05)

                results.append(result)
                break  # внутри страны достаточно первого (самого точного) правила

        results.sort(key=lambda item: item["confidence"], reverse=True)
        return results

    # ------------------------------------------------------------------

    def classify(self, number: str, country_code: str = None, plate_color: str = None, **kwargs) -> dict:
        """Лучший вариант; при ``country_code`` — только эта страна."""
        cleaned = clean_plate(number)

        if country_code:
            candidates = [
                result
                for result in self.matches(cleaned, plate_color=plate_color)
                if result["country_code"] == country_code
            ]
            if candidates:
                return candidates[0]
            return unknown_result(
                number=cleaned,
                country=COUNTRY_NAMES.get(country_code, country_code),
                country_code=country_code,
            )

        candidates = [
            result
            for result in self.matches(cleaned, plate_color=plate_color)
        ]

        if candidates:
            return candidates[0]

        return unknown_result(number=cleaned, country="Закавказье / Средняя Азия", country_code=None)

    # ------------------------------------------------------------------

    @staticmethod
    def _build(
        number,
        country_code,
        plate_type,
        category,
        category_name,
        confidence,
        region_code=None,
    ):
        return make_result(
            number=number,
            country=COUNTRY_NAMES.get(country_code, country_code),
            country_code=country_code,
            plate_type=plate_type,
            region_code=region_code,
            region=region_name(country_code, region_code),
            category=category,
            category_name=category_name,
            confidence=confidence,
        )
