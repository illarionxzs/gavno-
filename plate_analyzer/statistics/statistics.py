"""
Сводная статистика по базе распознанных автомобилей.

Модуль не зависит от GUI: принимает объект PlateDatabase и возвращает
готовые к отображению структуры данных.
"""

from __future__ import annotations


TYPE_LABELS = {
    "passenger": "Легковой",
    "truck": "Грузовой / автобус",
    "bus": "Автобус",
    "motorcycle": "Мотоцикл",
    "moped": "Мопед",
    "trailer": "Прицеп",
    "quadricycle": "Квадрицикл",
    "taxi": "Такси",
    "transit": "Транзитный",
    "temporary": "Временный ввоз",
    "tractor": "Трактор",
    "agricultural": "Сельхозтехника",
    "diplomatic": "Дипломатический",
    "consular": "Консульский",
    "diplomatic_trailer": "Диплом. прицеп",
    "police": "Милиция",
    "military": "Военный",
    "military_special": "Военный / спецназначение",
    "electric": "Электромобиль",
    "old": "Старый формат",
    "classic": "Ретро / олдтаймер",
    "dealer": "Дилерский / торговый",
    "testing": "Испытательный",
    "professional": "Профессиональный",
    "custom": "Индивидуальный / именной",
    "reduced": "Уменьшенный",
    "racing": "Спортивный",
    "unclassified": "Тип не определён",
    "unknown": "Не определён",
}

TYPE_GROUPS = {
    "passenger": "civil",
    "truck": "civil",
    "bus": "civil",
    "motorcycle": "civil",
    "moped": "civil",
    "trailer": "civil",
    "quadricycle": "civil",
    "electric": "civil",
    "old": "civil",
    "classic": "civil",
    "agricultural": "civil",
    "tractor": "civil",
    "reduced": "civil",
    "taxi": "service",
    "transit": "service",
    "temporary": "service",
    "dealer": "service",
    "testing": "service",
    "professional": "service",
    "custom": "service",
    "police": "special",
    "military": "special",
    "military_special": "special",
    "diplomatic": "special",
    "consular": "special",
    "diplomatic_trailer": "special",
    "racing": "special",
}

GROUP_LABELS = {
    "civil": "Гражданские",
    "service": "Служебные / временные",
    "special": "Специального назначения",
    "unknown": "Без классификации",
}

# Номера государственных служб и ведомств.
GOVERNMENT_TYPES = {
    "police",
    "military",
    "military_special",
    "diplomatic",
    "consular",
    "diplomatic_trailer",
}

# Всё, что не является обычным гражданским номером.
SPECIAL_TYPES = GOVERNMENT_TYPES | {
    "taxi",
    "transit",
    "temporary",
    "tractor",
    "dealer",
    "testing",
    "professional",
    "custom",
    "racing",
}

BELARUS_REGION_NAMES = {
    "0": "Военные / спецтранспорт",
    "1": "Брестская область",
    "2": "Витебская область",
    "3": "Гомельская область",
    "4": "Гродненская область",
    "5": "Минская область",
    "6": "Могилёвская область",
    "7": "г. Минск",
    "8": "г. Минск (доп.)",
}

COUNTRY_NAMES = {
    "BY": "Беларусь",
    "RU": "Россия",
    "KZ": "Казахстан",
}


def type_label(vehicle_type) -> str:
    if not vehicle_type:
        return "Не определён"
    return TYPE_LABELS.get(vehicle_type, str(vehicle_type))


def type_group(vehicle_type) -> str:
    return TYPE_GROUPS.get(vehicle_type, "unknown")


def _share(count, total) -> float:
    return round((count / total) * 100, 1) if total else 0.0


def build_statistics(db) -> dict:
    """Собирает все показатели, которые отображаются на вкладке статистики."""
    raw = db.get_statistics()
    total = raw["total_unique_vehicles"]

    countries = [
        {
            "country": row.get("country")
            or COUNTRY_NAMES.get(row.get("country_code"), "Не указана"),
            "country_code": row.get("country_code") or "—",
            "count": row["count"],
            "share": _share(row["count"], total),
        }
        for row in raw["countries"]
    ]

    types = []
    for row in raw["vehicle_types"]:
        code = row.get("vehicle_type") or "unknown"
        types.append(
            {
                "code": code,
                "label": type_label(code),
                "count": row["count"],
                "share": _share(row["count"], total),
                "group": type_group(code),
            }
        )

    government_count = sum(
        item["count"] for item in types if item["code"] in GOVERNMENT_TYPES
    )
    special_count = sum(
        item["count"] for item in types if item["code"] in SPECIAL_TYPES
    )

    groups_map = {}
    for item in types:
        group = item["group"]
        groups_map[group] = groups_map.get(group, 0) + item["count"]

    groups = [
        {
            "code": code,
            "label": GROUP_LABELS.get(code, code),
            "count": count,
            "share": _share(count, total),
        }
        for code, count in sorted(
            groups_map.items(), key=lambda pair: pair[1], reverse=True
        )
    ]

    regions = [
        {
            "country_code": row.get("country_code") or "—",
            "region_code": row.get("region_code") or "",
            "region": row.get("region") or "Не указан",
            "count": row["count"],
            "share": _share(row["count"], total),
        }
        for row in raw["regions"]
    ]

    top_regions = sorted(regions, key=lambda item: item["count"], reverse=True)[:12]

    belarus_regions = []
    for code, name in BELARUS_REGION_NAMES.items():
        count = sum(
            item["count"]
            for item in regions
            if item["country_code"] == "BY" and item["region_code"] == code
        )
        belarus_regions.append(
            {
                "region_code": code,
                "region": name,
                "count": count,
                "share": _share(count, total),
            }
        )

    other_countries = [
        item for item in countries if item["country_code"] not in ("BY", "RU")
    ]

    return {
        "total": total,
        "observations": raw.get("total_observations", 0),
        "countries": countries,
        "countries_count": len(countries),
        "regions": regions,
        "top_regions": top_regions,
        "belarus_regions": belarus_regions,
        "types": types,
        "groups": groups,
        "government_count": government_count,
        "government_share": _share(government_count, total),
        "special_count": special_count,
        "special_share": _share(special_count, total),
        "other_countries": other_countries,
        "last_seen": raw.get("last_seen"),
    }
