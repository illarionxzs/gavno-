"""Закавказье и Средняя Азия: Азербайджан, Армения, Грузия,
Казахстан, Киргизия, Таджикистан, Туркменистан, Узбекистан."""

from .classifier import AsiaClassifier
from .formats import ASIA_COUNTRIES
from .regions import ALL_REGIONS, COUNTRY_NAMES, PLATE_CODES, region_name

ASIA_CODES = tuple(ASIA_COUNTRIES)

__all__ = [
    "AsiaClassifier",
    "ASIA_COUNTRIES",
    "ASIA_CODES",
    "ALL_REGIONS",
    "COUNTRY_NAMES",
    "PLATE_CODES",
    "region_name",
]
