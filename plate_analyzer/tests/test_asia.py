"""Тесты форматов Закавказья и Средней Азии.

Покрывает восемь стран: Азербайджан, Армения, Грузия (Закавказье);
Казахстан, Киргизия, Таджикистан, Туркменистан, Узбекистан (Средняя Азия).

Запуск из папки plate_analyzer:

    .venv\\Scripts\\python.exe tests\\test_asia.py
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

from recognition.asia.classifier import AsiaClassifier  # noqa: E402
from recognition.asia.formats import ASIA_COUNTRIES  # noqa: E402
from recognition.asia.regions import (  # noqa: E402
    ALL_REGIONS,
    COUNTRY_NAMES,
    PLATE_CODES,
    region_name,
)
from recognition.asia_router import (  # noqa: E402
    classify_asia,
    read_country_mark,
)
from recognition.country_router import choose_country_result  # noqa: E402
from recognition.eu_router import classify_eu  # noqa: E402

ASIA = AsiaClassifier()

passed = 0
failed = []


def check(label, result, *, country=None, plate_type=None, category=None, region=None):
    global passed
    problems = []

    if not result:
        failed.append(f"{label}: пустой результат")
        return

    if country is not None and result.get("country_code") != country:
        problems.append(f"страна {result.get('country_code')} != {country}")
    if plate_type is not None and result.get("type") != plate_type:
        problems.append(f"тип {result.get('type')} != {plate_type}")
    if category is not None and result.get("category") != category:
        problems.append(f"категория {result.get('category')} != {category}")
    if region is not None and result.get("region") != region:
        problems.append(f"регион {result.get('region')!r} != {region!r}")

    if problems:
        failed.append(f"{label}: " + "; ".join(problems))
    else:
        passed += 1


# =========================================================
# 1. ВОСЕМЬ СТРАН ПРИСУТСТВУЮТ
# =========================================================

EXPECTED_COUNTRIES = ["AM", "AZ", "GE", "KG", "TJ", "TM", "UZ", "KZ"]

for code in EXPECTED_COUNTRIES:
    if code not in ASIA_COUNTRIES:
        failed.append(f"нет правил для страны {code}")
    elif code not in COUNTRY_NAMES:
        failed.append(f"нет названия страны для {code}")
    elif not ALL_REGIONS.get(code) and code not in ("GE",):
        # У Грузии новый формат региона не кодирует — это ожидаемо.
        failed.append(f"нет таблицы регионов для {code}")
    else:
        passed += 1

# =========================================================
# 2. ФОРМАТЫ ПО СТРАНАМ
# =========================================================

CASES = [
    # (страна, номер, тип, категория)
    # --- Закавказье ---
    ("GE", "AB123CD", "passenger", "CAR-2014"),
    ("GE", "EL101DA", "passenger", "CAR-2014"),
    ("GE", "AB695TH", "passenger", "CAR-2014"),
    ("GE", "ABC123", "old", "CAR-1993"),
    ("GE", "AB123C", "trailer", "TRAILER"),
    ("GE", "TR1234", "transit", "TRANSIT"),
    ("GE", "TG5678", "transit", "TRANSIT"),
    ("GE", "FG00001", "old", "FOREIGN"),
    ("AM", "12AB345", "passenger", "CAR"),
    ("AM", "01AA001", "passenger", "CAR"),
    ("AM", "123AB45", "police", "OFFICIAL"),
    ("AM", "12D345AM", "diplomatic", "DIPLOMATIC"),
    ("AZ", "90BE114", "passenger", "CAR-2011"),
    ("AZ", "10AZ100", "passenger", "CAR-2011"),
    ("AZ", "09AB123", "passenger", "CAR-2011"),
    ("AZ", "77BC456", "passenger", "CAR-2011"),
    ("AZ", "H023100", "old", "FOREIGN"),
    # --- Средняя Азия ---
    ("KZ", "001ABC01", "passenger", "CAR"),
    ("KZ", "123ABC17", "passenger", "CAR"),
    # «KZ» как СЕРИЯ (серые знаки старого образца): классификатор страны
    # получает уже очищенный номер, а склейку разбирает маршрутизатор.
    ("KZ", "001ABC01", "passenger", "CAR"),
    ("KZ", "A001ABC05", "old", "CAR-OLD"),
    ("KZ", "999XYZ20", "passenger", "CAR"),
    ("KG", "01-123ABC", "passenger", "CAR"),
    ("KG", "08-001PT", "police", "OFFICIAL"),
    ("KG", "09-123AB", "passenger", "MOTO"),
    ("KG", "02-1234H", "old", "FOREIGN"),
    ("TJ", "1234AB01", "passenger", "CAR-2014"),
    ("TJ", "123AB03", "passenger", "LEGAL"),
    ("TJ", "1234TT01", "passenger", "PUBLIC"),
    ("TJ", "A123BC05", "old", "CAR-1996"),
    ("TM", "AG1234CD", "passenger", "CAR-2010"),
    ("TM", "MR5678AB", "passenger", "CAR-2010"),
    ("TM", "A1234AH", "old", "CAR-1994"),
    ("TM", "12CD345", "diplomatic", "DIPLOMATIC"),
    ("UZ", "01A123BC", "passenger", "CAR"),
    ("UZ", "10B456DE", "passenger", "CAR"),
    ("UZ", "95C789AB", "passenger", "CAR"),
    ("UZ", "60456ABC", "passenger", "CAR-ALT"),
    ("UZ", "H123456", "old", "FOREIGN"),
    ("UZ", "D123", "diplomatic", "DIPLOMATIC"),
]

for country, number, plate_type, category in CASES:
    result = ASIA.classify(number=number, country_code=country)
    check(f"{country} {number}", result, country=country, plate_type=plate_type, category=category)

# =========================================================
# 3. ЧТО НЕ ДОЛЖНО ПРОХОДИТЬ
# =========================================================

NEGATIVE = [
    # Региона 99 в Казахстане нет.
    ("KZ", "123ABC99"),
    # Региона 12 в Узбекистане нет.
    ("UZ", "12C123BC"),
    # Провинции ZZ в Туркменистане нет.
    ("TM", "ZZ1234AB"),
    # Кода провинции 13 в Киргизии нет.
    ("KG", "13-123ABC"),
    # Региона 99 в Таджикистане нет.
    ("TJ", "1234AB99"),
    # Армянский код региона 99 не обслуживается.
    ("AM", "99AB345"),
]

for country, number in NEGATIVE:
    result = ASIA.classify(number=number, country_code=country)
    if result.get("type") == "unknown":
        passed += 1
    else:
        failed.append(f"negative {country} {number}: распознался как {result.get('type')}")

# =========================================================
# 4. РЕГИОНЫ РАЗБИРАЮТСЯ
# =========================================================

REGION_CASES = [
    ("KZ", "001ABC01", "01", "Астана"),
    ("KZ", "123ABC17", "17", "Шымкент"),
    ("UZ", "01A123BC", "01", "Ташкент (город)"),
    ("UZ", "90C789DE", "90", "Хорезмская область"),
    ("AZ", "90BE114", "90", "Баку"),
    ("AM", "12AB345", "12", "Армавирская область"),
    ("KG", "01-123ABC", "01", "Чуйская область / Бишкек"),
    ("TM", "AG1234CD", "AG", "Ашхабад"),
    ("TJ", "1234AB01", "01", "Душанбе"),
]

for country, number, code, name in REGION_CASES:
    result = ASIA.classify(number=number, country_code=country)
    if result.get("region_code") == code and result.get("region") == name:
        passed += 1
    else:
        failed.append(
            f"регион {country} {number}: {result.get('region_code')!r}/{result.get('region')!r} "
            f"!= {code!r}/{name!r}"
        )

if region_name("KZ", "01") == "Астана" and region_name("XX", "01") is None:
    passed += 1
else:
    failed.append("region_name работает неверно")

# =========================================================
# 5. КОД СТРАНЫ НА ЗНАКЕ
# =========================================================

def _box(x):
    return [[x, 0], [x + 10, 0], [x + 10, 10], [x, 10]]


MARK_CASES = [
    ([{"text": "90", "box": _box(0)}, {"text": "AZ", "box": _box(20)},
      {"text": "BE114", "box": _box(50)}], "AZ", "AZ"),
    ([{"text": "UZB", "box": _box(0)}, {"text": "01A123BC", "box": _box(50)}], "UZ", "UZB"),
    ([{"text": "KG", "box": _box(0)}, {"text": "01-123ABC", "box": _box(50)}], "KG", "KG"),
]

for detections, expected_code, expected_mark in MARK_CASES:
    code, mark = read_country_mark(detections)
    if code == expected_code and mark == expected_mark:
        passed += 1
    else:
        failed.append(f"read_country_mark: {code}/{mark} != {expected_code}/{expected_mark}")

# Код страны не должен выдумываться там, где его нет.
for detections in (
    [{"text": "AK5725-6", "confidence": 1.0}],
    [{"text": "BY", "confidence": 1.0}],
):
    code, mark = read_country_mark(detections)
    if code is None:
        passed += 1
    else:
        failed.append(f"read_country_mark придумал код {mark!r}")

# =========================================================
# 6. МАРШРУТИЗАТОР: КОД НА ЗНАКЕ РЕШАЕТ
# =========================================================

ROUTER_CASES = [
    ("90BE114", "AZ", "AZ"),
    ("12AB345", "AM", "AM"),
    ("AB123CD", "GE", "GE"),
    ("AB123CD", "AZ", "AZ"),
    ("01-123ABC", "KG", "KG"),
    ("01A123BC", "UZB", "UZ"),
    ("AG1234CD", "TM", "TM"),
    ("1234AB03", "TJ", "TJ"),
]

for number, mark, country in ROUTER_CASES:
    result = classify_asia(number, country_mark=mark)
    check(f"router {number} + {mark}", result, country=country)
    if result and result.get("source") != "plate_mark":
        failed.append(f"router {number} + {mark}: source={result.get('source')}")
    else:
        passed += 1

# Код страны главнее формата: чужой формат не подменяет страну.
foreign = classify_asia("AB123CD", country_mark="AZ")
if foreign and foreign.get("country_code") == "AZ" and foreign.get("type") == "unclassified":
    passed += 1
else:
    failed.append(f"код на знаке AZ не удержал страну: {foreign}")

# Казахстанский номер распознаётся и без кода страны (регион в регулярке).
kz_plain = classify_asia("001ABC01")
if kz_plain and kz_plain.get("country_code") == "KZ":
    passed += 1
else:
    failed.append(f"KZ без кода: {kz_plain}")

# Склеенный с кодом номер должен распознаваться после срезания кода.
for raw, country in (("AZ90BE114", "AZ"), ("KZ001ABC01", "KZ"), ("UZ01A123BC", "UZ")):
    result = classify_asia(raw)
    if result and result.get("country_code") == country:
        passed += 1
    else:
        failed.append(
            f"склейка {raw}: ожидалась {country}, получено "
            f"{(result or {}).get('country_code')}"
        )

# «KZ» как серия казахстанского номера не должна вырезать середину:
# KZ001ABC01 обязан остаться казахстанским, а не превратиться в «KZ001AB».
kz_series = classify_asia("KZ001ABC01")
if kz_series and kz_series.get("country_code") == "KZ":
    passed += 1
else:
    failed.append(f"KZ как серия: {kz_series}")

# Белорусские номера не должны уезжать в регион.
for by_number in ("1234AB5", "E123AB5", "7TBX6555"):
    result = classify_asia(by_number)
    if result is None:
        passed += 1
    else:
        failed.append(f"BY {by_number} -> {result.get('country_code')}")

# =========================================================
# 7. ЕВРОПА БОЛЬШЕ НЕ ДУБЛИРУЕТ ЗАКАВКАЗЬЕ
# =========================================================

for code in ("GE", "AM", "AZ"):
    if code in ASIA_COUNTRIES:
        passed += 1
    else:
        failed.append(f"{code} отсутствует в asia/formats.py")

for code in ("AT", "DE", "FR", "IT", "PL"):
    if code not in ASIA_COUNTRIES:
        passed += 1
    else:
        failed.append(f"европейская страна {code} попала в asia/formats.py")

# Европейский маршрутизатор не должен выдавать GE/AM/AZ по формату:
# этих стран больше нет в его таблице.
for number in ("AB123CD", "12AB345", "90BE114"):
    result = classify_eu(number)
    if result and result.get("country_code") in ("GE", "AM", "AZ"):
        failed.append(f"classify_eu всё ещё отдаёт Закавказье: {number} -> {result.get('country_code')}")
    else:
        passed += 1

# =========================================================
# 8. ЕДИНЫЙ ВЫБОР СТРАНЫ
# =========================================================

asia = {"country_code": "KZ", "type": "passenger", "confidence": 0.84}
eu = {"country_code": "FR", "type": "passenger", "confidence": 0.78}
by = {"country_code": "BY", "type": "old", "confidence": 0.6}
by_temp = {"country_code": "BY", "type": "temporary", "confidence": 0.7}

if choose_country_result(number="001ABC01", asia_result=asia, eu_result=eu,
                         fallback_result=None) is asia:
    passed += 1
else:
    failed.append("choose: сильный регион должен побеждать Европу")

# Национальный классификатор не побеждает регион автоматически: он
# выигрывает только при не меньшей уверенности (кроме «временного»).
strong_by = {"country_code": "BY", "type": "old", "confidence": 0.90}
if choose_country_result(number="X", asia_result=asia, eu_result=None,
                         fallback_result=strong_by) is strong_by:
    passed += 1
else:
    failed.append("choose: уверенная Беларусь должна побеждать регион")

if choose_country_result(number="X", asia_result=asia, eu_result=None,
                         fallback_result=by) is asia:
    passed += 1
else:
    failed.append("choose: менее уверенная Беларусь не должна перебивать регион")

strong_eu = {"country_code": "DE", "type": "passenger", "confidence": 0.85}
if choose_country_result(number="X", asia_result=asia, eu_result=strong_eu,
                         fallback_result=by_temp) is strong_eu:
    passed += 1
else:
    failed.append("choose: уверенный формат должен побеждать BY temporary")

if choose_country_result(number="X", asia_result=asia, eu_result=eu,
                         fallback_result=None) is asia:
    passed += 1
else:
    failed.append("choose: при двух форматах берётся более уверенный")

# =========================================================
# 9. НАЗВАНИЯ СТРАН НА ЗНАКЕ
# =========================================================

for mark, expected in (
    ("AZ", "AZ"), ("AZE", "AZ"), ("KGZ", "KG"), ("TJK", "TJ"),
    ("TKM", "TM"), ("UZB", "UZ"), ("GE", "GE"), ("GEO", "GE"),
    ("ARM", "AM"), ("KZ", "KZ"),
):
    if PLATE_CODES.get(mark) == expected:
        passed += 1
    else:
        failed.append(f"PLATE_CODES[{mark!r}] = {PLATE_CODES.get(mark)!r} != {expected!r}")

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
