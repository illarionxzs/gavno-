"""Тесты классификаторов PL / LT / LV / EE и маршрутизатора.

Запуск из папки plate_analyzer:

    .venv\\Scripts\\python.exe tests\\test_eu_classifiers.py

Тяжёлые зависимости (torch, rapidocr) не нужны — только re.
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

from recognition.estonia.classifier import EstoniaClassifier  # noqa: E402
from recognition.eu_router import classify_eu  # noqa: E402
from recognition.latvia.classifier import LatviaClassifier  # noqa: E402
from recognition.lithuania.classifier import LithuaniaClassifier  # noqa: E402
from recognition.poland.classifier import PolandClassifier  # noqa: E402
from recognition.text_selector import select_eu_plate  # noqa: E402

PL = PolandClassifier()
LT = LithuaniaClassifier()
LV = LatviaClassifier()
EE = EstoniaClassifier()

passed = 0
failed = []


def check(label, result, *, country=None, plate_type=None, category=None, region=None, color=None):
    global passed
    problems = []

    if country is not None and result.get("country_code") != country:
        problems.append(f"страна {result.get('country_code')} != {country}")
    if plate_type is not None and result.get("type") != plate_type:
        problems.append(f"тип {result.get('type')} != {plate_type}")
    if category is not None and result.get("category") != category:
        problems.append(f"категория {result.get('category')} != {category}")
    if region is not None and result.get("region") != region:
        problems.append(f"регион {result.get('region')} != {region}")
    if color is not None and result.get("category_name") != color:
        problems.append(f"название {result.get('category_name')} != {color}")

    if problems:
        failed.append(f"{label}: " + "; ".join(problems) + f"  -> {result}")
    else:
        passed += 1


# =========================================================
# ПОЛЬША
# =========================================================

check("PL WE12345 (легковой)", PL.classify("WE12345"), country="PL", plate_type="passenger")
check("PL WE12345 регион", PL.classify("WE12345"), region="Мазовецкое")
check("PL WE1234A", PL.classify("WE1234A"), country="PL", plate_type="passenger")
check("PL WE123JK", PL.classify("WE123JK"), country="PL", plate_type="passenger")
check("PL WE1J345", PL.classify("WE1J345"), country="PL", plate_type="passenger")
check("PL WPR12JK (3-буквенный повят)", PL.classify("WPR12JK"), country="PL", plate_type="passenger")
check("PL WPR12345", PL.classify("WPR12345"), country="PL", plate_type="passenger")
check("PL WX12J4 (мото)", PL.classify("WX12J4"), country="PL", plate_type="motorcycle")
check("PL SZ08A (ретро)", PL.classify("SZ08A"), country="PL", plate_type="classic")
check("PL CBR7C (ретро)", PL.classify("CBR7C"), country="PL", plate_type="classic")
check("PL C009 (уменьшенный)", PL.classify("C009"), country="PL", plate_type="reduced")
check("PL D65889 (временный)", PL.classify("D65889"), country="PL", plate_type="temporary")
check("PL S1355B (испытательный)", PL.classify("S1355B"), country="PL", plate_type="testing")
check("PL P3501P07 (профессиональный)", PL.classify("P3501P07"), country="PL", plate_type="professional")
check("PL W1KOT (именной)", PL.classify("W1KOT"), country="PL", plate_type="custom")
check("PL W005761 (дипломат)", PL.classify("W005761"), country="PL", plate_type="diplomatic")
check("PL AE12345 (новая буква A)", PL.classify("AE12345"), region="Мазовецкое")
check("PL QA12345 (Q запрещена)", PL.classify("QA12345"), plate_type="unknown")
check(
    "PL WE12345 зелёный фон",
    PL.classify("WE12345", plate_color="green"),
    country="PL",
    plate_type="electric",
)

# =========================================================
# ЛИТВА
# =========================================================

check("LT ABC123", LT.classify("ABC123"), country="LT", plate_type="passenger")
check("LT AB123 (прицеп)", LT.classify("AB123"), country="LT", plate_type="trailer")
check("LT 123AB (мото)", LT.classify("123AB"), country="LT", plate_type="motorcycle")
check("LT 12ABC (мопед)", LT.classify("12ABC"), country="LT", plate_type="moped")
check("LT AB12 (квадрицикл)", LT.classify("AB12"), country="LT", plate_type="quadricycle")
check("LT EV1234 (электро)", LT.classify("EV1234"), country="LT", plate_type="electric")
check("LT EA1234 (электро)", LT.classify("EA1234"), country="LT", plate_type="electric")
check("LT 1234AB (транзит)", LT.classify("1234AB"), country="LT", plate_type="temporary")
check("LT 1234A (транзит мото)", LT.classify("1234A"), country="LT", plate_type="temporary")
check("LT P12345 (дилер)", LT.classify("P12345"), country="LT", plate_type="dealer")
check("LT T12345 (такси)", LT.classify("T12345"), country="LT", plate_type="taxi")
check("LT LK006D (армия)", LT.classify("LK006D"), country="LT", plate_type="military")
check("LT H02401 (ретро)", LT.classify("H02401"), country="LT", plate_type="old")
check("LT A1234B (сельхоз)", LT.classify("A1234B"), country="LT", plate_type="agricultural")
diplomatic_lt = LT.classify("013123")
check("LT 013123 (дипломат)", diplomatic_lt, country="LT", plate_type="diplomatic")
check("LT 013123 миссия", diplomatic_lt, region=None)
if diplomatic_lt.get("mission") != "Швеция":
    failed.append(f"LT 013123 миссия: {diplomatic_lt.get('mission')} != Швеция")
else:
    passed += 1

# =========================================================
# ЛАТВИЯ
# =========================================================

check("LV AB1234", LV.classify("AB1234"), country="LV", plate_type="passenger")
check("LV AB123 (старый)", LV.classify("AB123"), country="LV", plate_type="passenger")
check("LV A1234 (прицеп)", LV.classify("A1234"), country="LV", plate_type="trailer")
check("LV A123B (прицеп 2020-х)", LV.classify("A123B"), country="LV", plate_type="trailer")
check("LV TX1234 (такси)", LV.classify("TX1234"), country="LV", plate_type="taxi")
check("LV CD1234 (дипломат)", LV.classify("CD1234"), country="LV", plate_type="diplomatic")
check("LV LA1234 (армия)", LV.classify("LA1234"), country="LV", plate_type="military")
check("LV VS1234 (ретро)", LV.classify("VS1234"), country="LV", plate_type="old")
check("LV TA1234 (мото)", LV.classify("TA1234"), country="LV", plate_type="motorcycle")
check("LV TX1234 жёлтый фон", LV.classify("TX1234", plate_color="yellow"), country="LV", plate_type="taxi")

# =========================================================
# ЭСТОНИЯ
# =========================================================

check("EE 123ABC (A1)", EE.classify("123ABC"), country="EE", plate_type="passenger")
check("EE 12ABC (A3)", EE.classify("12ABC"), country="EE", plate_type="reduced")
check("EE 123A (B3 мопед)", EE.classify("123A"), country="EE", plate_type="moped")
check("EE 12AB (B1 мото)", EE.classify("12AB"), country="EE", plate_type="motorcycle")
check("EE A123 (A9 ретро)", EE.classify("A123"), country="EE", plate_type="classic")
check("EE AB1234 (D1/E1)", EE.classify("AB1234"), country="EE", plate_type="transit")
check("EE AB123 (D2)", EE.classify("AB123"), country="EE", plate_type="transit")
check("EE PROOV1234 (A8)", EE.classify("PROOV1234"), country="EE", plate_type="dealer")
check("EE CD1234 (A4)", EE.classify("CD1234"), country="EE", plate_type="diplomatic")
check("EE CMD123 (A5)", EE.classify("CMD123"), country="EE", plate_type="diplomatic")
check("EE SP0123 (A10)", EE.classify("SP0123"), country="EE", plate_type="racing")
check(
    "EE AB1234 транзит по красному",
    EE.classify("AB1234", plate_color="red"),
    country="EE",
    plate_type="transit",
)
transit_confidence = EE.classify("AB1234", plate_color="red")["confidence"]
if transit_confidence < 0.85:
    failed.append(f"EE AB1234 красный: confidence {transit_confidence} < 0.85")
else:
    passed += 1

# =========================================================
# МАРШРУТИЗАТОР
# =========================================================

router_cases = [
    ("AB123", "LT", "trailer"),        # LT-прицеп увереннее LV и EE
    ("AB1234", "LV", "passenger"),     # LV-стандарт увереннее EE-транзита
    ("123ABC", "EE", "passenger"),     # только Эстония
    ("ABC123", "LT", "passenger"),     # только Литва
    ("WE12345", "PL", "passenger"),    # только Польша
    ("QQQQQQ", None, None),            # мусор: нет цифр
]

for number, country, plate_type in router_cases:
    result = classify_eu(number)
    if country is None:
        if result is not None:
            failed.append(f"router {number}: ожидался None, получено {result}")
        else:
            passed += 1
        continue
    check(f"router {number}", result, country=country, plate_type=plate_type)

# Полоса решает конфликт
strip_ee = classify_eu("AB1234", strip_code="EE")
check("router AB1234 + полоса EE", strip_ee, country="EE", plate_type="transit")

# Полоса главнее формата: код «PL» на знаке означает Польшу, даже если
# сам номер больше похож на эстонский. Тип в таком случае — unclassified.
strip_pl = classify_eu("123ABC", strip_code="PL")
if (
    strip_pl
    and strip_pl.get("country_code") == "PL"
    and strip_pl.get("type") == "unclassified"
    and strip_pl.get("source") == "strip"
):
    passed += 1
else:
    failed.append(f"router 123ABC + полоса PL: {strip_pl}")

# Ничья: CD1234 подходит и Латвии (дипломат), и Эстонии (A4)
tie = classify_eu("CD1234")
if not tie or not tie.get("ambiguous"):
    failed.append(f"router CD1234: ожидалась неоднозначность, получено {tie}")
else:
    passed += 1

# OCR приклеил код синей полосы к номеру
glued_cases = [
    ("PLWE12345", "PL", "WE12345"),
    ("LT123AB", "LT", "123AB"),
    ("EST123ABC", "EE", "123ABC"),
    ("LVAB1234", "LV", "AB1234"),
    ("WE12345PL", "PL", "WE12345"),
    ("JGR129LT", "LT", "JGR129"),
    ("123ABCEST", "EE", "123ABC"),
]
for raw, country, number in glued_cases:
    result = classify_eu(raw)
    if not result or result.get("country_code") != country or result.get("number") != number:
        failed.append(f"router склейка {raw}: {result}")
    else:
        passed += 1

# Пустой номер
if classify_eu("") is None:
    passed += 1
else:
    failed.append("router '': ожидался None")

# =========================================================
# ВЫБОР НОМЕРА СРЕДИ OCR-БЛОКОВ
# =========================================================

# Реальный набор блоков с фото «555 KGB» (рамка дилера, сайт, телефон).
ee_blocks = [
    {"text": "555 KGB", "confidence": 0.999, "box": [[104, 187], [502, 73], [532, 181], [135, 295]]},
    {"text": "Tel. 6112 000", "confidence": 0.985, "box": [[390, 215], [489, 187], [493, 204], [395, 232]]},
    {"text": "www.audi.ee", "confidence": 0.999, "box": [[274, 249], [364, 223], [369, 240], [278, 265]]},
    {"text": "EST", "confidence": 0.999, "box": [[62, 272], [112, 258], [120, 287], [71, 301]]},
    {"text": "Audi Tallinn", "confidence": 0.994, "box": [[156, 282], [245, 257], [250, 274], [161, 299]]},
    {"text": "0000", "confidence": 0.774, "box": [[129, 292], [153, 284], [156, 295], [133, 302]]},
]

selected = select_eu_plate([ee_blocks])
if not selected or selected["text"] != "555KGB":
    failed.append(f"selector 555 KGB: {selected}")
else:
    passed += 1

if not selected or selected["result"]["country_code"] != "EE":
    failed.append(f"selector 555 KGB страна: {selected}")
else:
    passed += 1

# OCR разбил номер на два блока — склейка должна сработать.
split_blocks = [
    {"text": "555", "confidence": 1.0, "box": [[10, 0], [60, 0], [60, 40], [10, 40]]},
    {"text": "KGB", "confidence": 1.0, "box": [[70, 0], [130, 0], [130, 40], [70, 40]]},
]
selected = select_eu_plate([split_blocks])
if not selected or selected["text"] != "555KGB":
    failed.append(f"selector склейка 555+KGB: {selected}")
else:
    passed += 1

# Только текст рамки — номера нет.
frame_only = [[{"text": "Audi Tallinn", "confidence": 1.0},
               {"text": "www.audi.ee", "confidence": 1.0},
               {"text": "EST", "confidence": 1.0}]]
if select_eu_plate(frame_only) is None:
    passed += 1
else:
    failed.append(f"selector рамка: {select_eu_plate(frame_only)}")

# Белорусские номера, которые не бывают польскими, не должны находиться.
# («AB12341» сюда не входит: после 2022 года это ещё и валидный
# польский формат A + AB + 12341 — такие разводит маршрутизатор,
# отдавая приоритет BY без синей полосы.)
for by_number in ("1234AB5", "E123AB5"):
    if select_eu_plate([[{"text": by_number, "confidence": 1.0}]]) is None:
        passed += 1
    else:
        failed.append(f"selector BY {by_number}: {select_eu_plate([[{'text': by_number, 'confidence': 1.0}]])}")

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
