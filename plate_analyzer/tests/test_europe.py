"""Тесты форматов остальной Европы и маршрутизатора.

Запуск из папки plate_analyzer:

    .venv\\Scripts\\python.exe tests\\test_europe.py
"""

import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from recognition.europe.classifier import EuropeClassifier  # noqa: E402
from recognition.europe.formats import COUNTRY_NAMES, STRIP_CODES  # noqa: E402
from recognition.eu_router import classify_eu  # noqa: E402

EUROPE = EuropeClassifier()

passed = 0
failed = []


def check(label, result, *, country=None, plate_type=None, category=None):
    global passed
    problems = []

    if country is not None and result.get("country_code") != country:
        problems.append(f"страна {result.get('country_code')} != {country}")
    if plate_type is not None and result.get("type") != plate_type:
        problems.append(f"тип {result.get('type')} != {plate_type}")
    if category is not None and result.get("category") != category:
        problems.append(f"категория {result.get('category')} != {category}")

    if problems:
        failed.append(f"{label}: " + "; ".join(problems) + f"  -> {result}")
    else:
        passed += 1


# =========================================================
# ФОРМАТЫ ПО СТРАНАМ
# =========================================================

CASES = [
    # (страна, номер, тип, категория)
    ("AT", "W12345", "passenger", "CAR"),
    ("AT", "S1234AB", "passenger", "CAR"),
    ("BE", "1ABC234", "passenger", "CAR"),
    ("BE", "ABC123", "passenger", "CAR-OLD"),
    ("BE", "123ABC", "passenger", "CAR-OLD"),
    ("BG", "CA1234AB", "passenger", "CAR"),
    ("BG", "EA1234AB", "electric", "EV"),
    ("HR", "ZG1234AB", "passenger", "CAR"),
    ("HR", "ZG123AB", "passenger", "CAR"),
    ("HR", "ZG1234A", "passenger", "CAR-SHORT"),
    ("CY", "ABC123", "passenger", "CAR"),
    ("CZ", "1A23456", "passenger", "CAR"),
    ("CZ", "1AB2345", "passenger", "CAR-2L"),
    ("DK", "AB12345", "passenger", "CAR"),
    ("DK", "AB1234", "trailer", "TRAILER"),
    ("FI", "ABC123", "passenger", "CAR"),
    ("FR", "AB123CD", "passenger", "SIV"),
    ("FR", "1234AB56", "passenger", "SIV-OLD"),
    ("FR", "225AMN34", "passenger", "SIV-OLD"),
    ("FR", "8316VY68", "passenger", "SIV-OLD"),
    ("DE", "BAB1234", "passenger", "CAR"),
    ("DE", "BAB1234E", "electric", "EV"),
    ("GR", "ABE1234", "passenger", "CAR"),
    ("HU", "ABCD123", "passenger", "CAR"),
    ("HU", "AB123CD", "passenger", "CAR-OLD"),
    ("IE", "181D12345", "passenger", "CAR"),
    ("IT", "AB123CD", "passenger", "CAR"),
    ("IT", "AB695TH", "passenger", "CAR"),
    # Грузия, Армения и Азербайджан переехали в recognition/asia/ —
    # их форматы проверяет tests/test_asia.py.
    ("LU", "AB1234", "passenger", "CAR"),
    ("LU", "AB123", "passenger", "CAR-OLD"),
    ("MT", "ABC123", "passenger", "CAR"),
    ("MT", "TAXI001M", "taxi", "TAXI"),
    ("MT", "TR1234", "trailer", "TRAILER"),
    ("MT", "BUS001", "bus", "BUS"),
    ("NL", "ABC12D", "passenger", "SIDECODE-11"),
    ("NL", "AB12CD", "passenger", "SIDECODE-4"),
    ("NL", "GL267H", "passenger", "SIDECODE-9"),
    ("NL", "1ABC23", "passenger", "SIDECODE-8"),
    ("NL", "12ABC3", "passenger", "SIDECODE-7"),
    ("NL", "ABCD12", "passenger", "SIDECODE-5"),
    ("NL", "12ABCD", "passenger", "SIDECODE-6"),
    ("NO", "AB12345", "passenger", "CAR"),
    ("NO", "EL12345", "electric", "EV"),
    ("PT", "AB12CD", "passenger", "CAR-2020"),
    ("PT", "12AB34", "passenger", "CAR-2005"),
    ("RO", "B123ABC", "passenger", "CAR"),
    ("SK", "AB123CD", "passenger", "CAR"),
    ("SI", "LJ123AB", "passenger", "CAR"),
    ("ES", "1234ABC", "passenger", "CAR"),
    ("SE", "ABC123", "passenger", "CAR"),
    ("SE", "ABC12A", "passenger", "CAR-2019"),
    ("CH", "ZH123456", "passenger", "CAR"),
    ("GB", "AB12CDE", "passenger", "CAR-2001"),
    ("GB", "A123BCD", "passenger", "CAR-1983"),
    ("IS", "ABC12", "passenger", "CAR"),
    ("IS", "AB123", "passenger", "CAR-OLD"),
    ("RS", "BG123AB", "passenger", "CAR"),
    ("RS", "BG123TX", "taxi", "TAXI"),
    ("BA", "A12B345", "passenger", "CAR-2021"),
    ("ME", "CGAB123", "passenger", "CAR"),
    ("MK", "SK1234AB", "passenger", "CAR"),
    ("AL", "AB123CD", "passenger", "CAR"),
    ("MD", "ABC123", "passenger", "CAR"),
    ("UA", "AA1234BB", "passenger", "CAR"),
    ("TR", "34ABC123", "passenger", "CAR"),
    ("AD", "A1234", "passenger", "CAR"),
    ("MC", "X1234", "passenger", "CAR"),
    ("SM", "X1234", "passenger", "CAR"),
    ("LI", "FL12345", "passenger", "CAR"),
    ("XK", "01234AB", "passenger", "CAR"),
]

for country, number, plate_type, category in CASES:
    result = EUROPE.classify(number=number, country_code=country)
    check(f"{country} {number}", result, country=country, plate_type=plate_type, category=category)

# =========================================================
# ЧТО НЕ ДОЛЖНО ПРОХОДИТЬ
# =========================================================

NEGATIVE = [
    # Провинция Турции 99 не существует (всего 81).
    ("TR", "99ABC123"),
    # В бельгийском формате не бывает нуля перед буквами.
    ("BE", "0ABC123"),
    # Лишняя длина.
    ("DE", "BAB12345"),
    ("ES", "1234ABCD"),
    # «AB» — не существующий код повята, значит это не Польша.
    ("PL", "AB695TH"),
]

for country, number in NEGATIVE:
    result = EUROPE.classify(number=number, country_code=country)
    if result.get("type") == "unknown":
        passed += 1
    else:
        failed.append(f"negative {country} {number}: {result}")

# =========================================================
# ПОЛОСА: КОД -> СТРАНА
# =========================================================

STRIP_EXPECTATIONS = {
    "A": "AT", "B": "BE", "BG": "BG", "CH": "CH", "CY": "CY", "CZ": "CZ",
    "D": "DE", "DK": "DK", "E": "ES", "EST": "EE", "F": "FR", "FIN": "FI",
    "GB": "GB", "GR": "GR", "H": "HU", "HR": "HR", "I": "IT", "IRL": "IE",
    "IS": "IS", "L": "LU", "LT": "LT", "LV": "LV", "M": "MT", "N": "NO",
    "NL": "NL", "P": "PT", "PL": "PL", "RO": "RO", "S": "SE", "SK": "SK",
    "SLO": "SI", "SRB": "RS", "BIH": "BA", "MNE": "ME", "MK": "MK",
    "AL": "AL", "MD": "MD", "UA": "UA", "RSM": "SM", "AND": "AD",
}

for strip, expected in STRIP_EXPECTATIONS.items():
    if STRIP_CODES.get(strip) == expected:
        passed += 1
    else:
        failed.append(f"strip {strip}: {STRIP_CODES.get(strip)} != {expected}")

# =========================================================
# МАРШРУТИЗАТОР: ПОЛОСА РЕШАЕТ СПОРНЫЕ ФОРМАТЫ
# =========================================================

ROUTER_CASES = [
    # (номер, код полосы, ожидаемая страна)
    ("AB123CD", "F", "FR"),     # FR / IT / AL / SK — решает полоса
    ("AB123CD", "SK", "SK"),
    ("AB123CD", "AL", "AL"),
    ("ABC123", "CY", "CY"),     # CY / FI / MT / MD
    ("ABC123", "M", "MT"),
    ("ABE1234", "GR", "GR"),
    ("8316VY68", "F", "FR"),
    ("225AMN34", "F", "FR"),
    ("AB1234", "D", "DE"),      # DE / LU / CH / PT
    ("AB1234", "L", "LU"),
    ("AB12CD", "P", "PT"),
    ("ABCD123", "H", "HU"),
    ("AA1234BB", "UA", "UA"),
    ("1234ABC", "E", "ES"),
    ("BAB1234", "D", "DE"),
    ("AB12CDE", "GB", "GB"),
]

for number, strip, country in ROUTER_CASES:
    result = classify_eu(number, strip_code=strip)
    check(f"router {number} + {strip}", result, country=country)
    if result and result.get("source") != "strip":
        failed.append(f"router {number} + {strip}: source={result.get('source')}")
    else:
        passed += 1

# =========================================================
# МАРШРУТИЗАТОР БЕЗ ПОЛОСЫ: СОБИРАЕТ НЕОДНОЗНАЧНОСТЬ
# =========================================================

ambiguous = classify_eu("AB123CD")
if not ambiguous or not ambiguous.get("ambiguous"):
    failed.append(f"router AB123CD без полосы: {ambiguous}")
else:
    passed += 1

# «3 буквы + 3 цифры» без полосы — это и Германия, и Литва, и Швеция…
# Реальный случай: фото Mercedes с номером S SV 705 (полоса 17x33 px,
# код «D» не читается). Должна быть честная неоднозначность со списком.
german = classify_eu("SSV705")
if not german or not german.get("ambiguous"):
    failed.append(f"router SSV705: ожидалась неоднозначность, получено {german}")
else:
    passed += 1

german_alternatives = set((german or {}).get("alternatives") or [])
if {"DE", "SE", "FI", "MT", "CY", "MD"} & german_alternatives:
    passed += 1
else:
    failed.append(f"router SSV705 alternatives: {german_alternatives}")

if ambiguous and "IT" in (ambiguous.get("alternatives") or []):
    passed += 1
else:
    failed.append(f"router AB123CD alternatives: {ambiguous}")

# Белорусский номер не должен улетать в Европу.
for by_number in ("1234AB5", "E123AB5", "7TBX6555"):
    result = classify_eu(by_number)
    if result is None:
        passed += 1
    else:
        failed.append(f"BY {by_number} -> {result}")

# Полоса прочитана, а формат незнакомый: страна всё равно должна сохраниться.
fallback = classify_eu("XQ999Z", strip_code="MC")
if (
    fallback
    and fallback.get("country_code") == "MC"
    and fallback.get("type") == "unclassified"
):
    passed += 1
else:
    failed.append(f"strip fallback MC: {fallback}")

# =========================================================
# КОД СТРАНЫ ВМЕСТО КОДА С ПОЛОСЫ
# =========================================================

for iso, number in (("DE", "BAB1234"), ("EE", "123ABC"), ("PL", "WE12345")):
    result = classify_eu(number, strip_code=iso)
    if result and result.get("country_code") == iso and result.get("source") == "strip":
        passed += 1
    else:
        failed.append(f"ISO-полоса {iso} {number}: {result}")

# =========================================================
# НАЗВАНИЯ СТРАН
# =========================================================

for code in STRIP_CODES.values():
    if code not in COUNTRY_NAMES:
        failed.append(f"нет названия страны для {code}")
    else:
        passed += 1

# =========================================================
# ИТОГИ
# =========================================================

print("=" * 60)
print(f"Пройдено: {passed}")
print(f"Провалено: {len(failed)}")

for item in failed:
    print("  [FAIL]", item)

print("=" * 60)
sys.exit(1 if failed else 0)
