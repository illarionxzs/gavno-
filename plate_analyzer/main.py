"""Консольный режим обработки папки test_images.

Графическое приложение использует тот же движок распознавания
(processing.analyzer), поэтому логика консоли и GUI полностью совпадает.

Запуск:
    python main.py
    python app.py --console
"""

from __future__ import annotations

import sys
from pathlib import Path

from processing.analyzer import (
    DEFAULT_IMAGES_DIR,
    IMAGE_EXTENSIONS,
    STATUS_ERROR,
    STATUS_NO_PLATE,
    STATUS_RECOGNIZED,
    STATUS_UNRECOGNIZED,
    PlateAnalyzer,
    PROJECT_ROOT,
)
from storage.database import PlateDatabase

IMAGES_DIR = DEFAULT_IMAGES_DIR


def print_general_report(db: PlateDatabase):
    stats = db.get_statistics()

    print("\n" + "=" * 55)
    print("📊 ОБЩАЯ СТАТИСТИКА ПО БАЗЕ ДАННЫХ")
    print(f"Всего уникальных машин: {stats['total_unique_vehicles']}")
    print(f"Всего наблюдений: {stats['total_observations']}")
    print("=" * 55)

    print("\n🌍 По странам:")
    for country_info in stats["countries"]:
        print(
            f"  • {country_info['country']} "
            f"({country_info['country_code']}): "
            f"{country_info['count']} шт."
        )

    print("\n📍 Распределение по регионам (РФ и Беларусь):")

    filtered_regions = [
        r for r in stats["regions"]
        if r.get("country_code") in ("BY", "RU")
    ]

    if not filtered_regions:
        print("  (Нет данных по регионам)")
    else:
        for reg in filtered_regions:
            c_code = reg.get("country_code") or "N/A"
            r_code = reg.get("region_code") or "N/A"
            r_name = reg.get("region") or "Не указан"
            count = reg.get("count", 0)
            print(
                f"  [{c_code}] Регион {r_code} "
                f"({r_name}): {count} шт."
            )

    print("=" * 55)


def main():
    db = PlateDatabase()
    analyzer = PlateAnalyzer(verbose=True)

    if not IMAGES_DIR.exists():
        print(f"Папка с изображениями не найдена: {IMAGES_DIR}")
        return

    image_paths = sorted(
        path
        for path in IMAGES_DIR.rglob("*")
        if path.is_file()
        and path.suffix.lower() in IMAGE_EXTENSIONS
    )

    print(f"Найдено фотографий: {len(image_paths)}")

    processed_count = 0
    skipped_count = 0
    error_count = 0

    for image_path in image_paths:
        source_path = image_path.relative_to(PROJECT_ROOT).as_posix()
        db_path = str(image_path.resolve())

        print("\n" + "=" * 65)
        print(f"Фотография: {source_path}")

        if db.is_file_processed(db_path):
            print("Уже обработана — пропускаем.")
            skipped_count += 1
            continue

        result = analyzer.process(
            image_path,
            source_path=source_path,
            log=lambda message: print(f"  {message}"),
        )

        if result.status == STATUS_RECOGNIZED:
            saved = db.add_vehicle(result.result, db_path)
            if saved is not None:
                vehicle_id, is_new = saved
                print(
                    f"{'Новый автомобиль сохранён' if is_new else 'Автомобиль уже известен'}: "
                    f"ID={vehicle_id}"
                )
            db.mark_file_processed(db_path, status="done")
            processed_count += 1

        elif result.status == STATUS_NO_PLATE:
            print("Номер не найден.")
            db.mark_file_processed(db_path, status="done")
            processed_count += 1

        elif result.status == STATUS_UNRECOGNIZED:
            print("Номер не соответствует известному формату.")
            db.mark_file_processed(db_path, status="done")
            processed_count += 1

        else:
            error_count += 1
            print(
                f"Ошибка обработки {source_path}: "
                f"{result.error}"
            )
            try:
                db.mark_file_processed(
                    db_path, status="error", error=result.error,
                )
            except Exception as db_exc:
                print(f"Не удалось записать ошибку в БД: {db_exc}")

    print("\n" + "=" * 65)
    print("=== ИТОГИ ПАКЕТНОЙ ОБРАБОТКИ ===")
    print(f"Всего найдено: {len(image_paths)}")
    print(f"Обработано: {processed_count}")
    print(f"Пропущено ранее обработанных: {skipped_count}")
    print(f"Ошибок: {error_count}")

    print_general_report(db)


if __name__ == "__main__":
    sys.exit(main())
