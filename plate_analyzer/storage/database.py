import sqlite3
from pathlib import Path

from app_paths import DB_PATH


DEFAULT_DB_PATH = DB_PATH


class PlateDatabase:
    def __init__(self, db_path=DEFAULT_DB_PATH):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )
        self._create_tables()

    def _connect(self):
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _create_tables(self):
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS vehicles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    country_code TEXT NOT NULL,
                    number TEXT NOT NULL,
                    country TEXT NOT NULL,
                    vehicle_type TEXT,
                    region_code TEXT,
                    region TEXT,
                    first_seen TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    last_seen TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(country_code, number)
                );

                CREATE TABLE IF NOT EXISTS observations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    vehicle_id INTEGER NOT NULL,
                    image_path TEXT NOT NULL,
                    observed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    ocr_corrected INTEGER NOT NULL DEFAULT 0,
                    ocr_original TEXT,
                    FOREIGN KEY(vehicle_id)
                        REFERENCES vehicles(id),
                    UNIQUE(vehicle_id, image_path)
                );

                CREATE TABLE IF NOT EXISTS processed_files (
                    image_path TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    error TEXT,
                    processed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                """
            )

    @staticmethod
    def _normalize_number(number):
        return "".join(str(number).upper().split())

    def add_vehicle(self, result, image_path):
        """
        Сохраняет распознанный автомобиль и наблюдение.

        Возвращает:
            (vehicle_id, is_new)
        """
        if not result or result.get("type") == "unknown":
            return None

        country_code = result.get("country_code")
        country = result.get("country")
        number = self._normalize_number(
            result.get("number", "")
        )

        if not country_code or not country or not number:
            return None

        image_path = str(Path(image_path).resolve())

        with self._connect() as connection:
            existing = connection.execute(
                """
                SELECT id
                FROM vehicles
                WHERE country_code = ? AND number = ?
                """,
                (country_code, number),
            ).fetchone()

            is_new = existing is None

            connection.execute(
                """
                INSERT INTO vehicles (
                    country_code,
                    number,
                    country,
                    vehicle_type,
                    region_code,
                    region
                )
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(country_code, number)
                DO UPDATE SET
                    last_seen = CURRENT_TIMESTAMP
                """,
                (
                    country_code,
                    number,
                    country,
                    result.get("type"),
                    result.get("region_code"),
                    result.get("region"),
                ),
            )

            vehicle = connection.execute(
                """
                SELECT id
                FROM vehicles
                WHERE country_code = ? AND number = ?
                """,
                (country_code, number),
            ).fetchone()

            vehicle_id = vehicle["id"]

            connection.execute(
                """
                INSERT INTO observations (
                    vehicle_id,
                    image_path,
                    ocr_corrected,
                    ocr_original
                )
                VALUES (?, ?, ?, ?)
                ON CONFLICT(vehicle_id, image_path)
                DO NOTHING
                """,
                (
                    vehicle_id,
                    image_path,
                    int(bool(result.get("ocr_corrected"))),
                    result.get("ocr_original"),
                ),
            )

        return vehicle_id, is_new

    def mark_file_processed(self, image_path, status="done", error=None):
        image_path = str(Path(image_path).resolve())

        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO processed_files (
                    image_path, status, error
                )
                VALUES (?, ?, ?)
                ON CONFLICT(image_path)
                DO UPDATE SET
                    status = excluded.status,
                    error = excluded.error,
                    processed_at = CURRENT_TIMESTAMP
                """,
                (image_path, status, error),
            )

    def is_file_processed(self, image_path):
        image_path = str(Path(image_path).resolve())

        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT status
                FROM processed_files
                WHERE image_path = ?
                """,
                (image_path,),
            ).fetchone()

        return row is not None and row["status"] == "done"

    def get_statistics(self):
        with self._connect() as connection:
            total = connection.execute(
                "SELECT COUNT(*) AS count FROM vehicles"
            ).fetchone()["count"]

            observations_total = connection.execute(
                "SELECT COUNT(*) AS count FROM observations"
            ).fetchone()["count"]

            countries = connection.execute(
                """
                SELECT country, country_code, COUNT(*) AS count
                FROM vehicles
                GROUP BY country, country_code
                ORDER BY count DESC, country
                """
            ).fetchall()

            regions = connection.execute(
                """
                SELECT country, country_code, region, region_code,
                       COUNT(*) AS count
                FROM vehicles
                WHERE region IS NOT NULL
                GROUP BY country, country_code, region, region_code
                ORDER BY country, count DESC, region
                """
            ).fetchall()

            vehicle_types = connection.execute(
                """
                SELECT vehicle_type, COUNT(*) AS count
                FROM vehicles
                GROUP BY vehicle_type
                ORDER BY count DESC, vehicle_type
                """
            ).fetchall()

            # Типы в разрезе стран — для отчётов по новым странам
            # (Европа, Закавказье, Средняя Азия), где один и тот же
            # тип знака может называться по-разному.
            types = connection.execute(
                """
                SELECT country_code, country, vehicle_type, COUNT(*) AS count
                FROM vehicles
                GROUP BY country_code, country, vehicle_type
                ORDER BY country_code, count DESC
                """
            ).fetchall()

            last_seen = connection.execute(
                "SELECT MAX(last_seen) AS last_seen FROM vehicles"
            ).fetchone()["last_seen"]

        return {
            "total_unique_vehicles": total,
            "total_observations": observations_total,
            "countries": [dict(row) for row in countries],
            "regions": [dict(row) for row in regions],
            "vehicle_types": [dict(row) for row in vehicle_types],
            "types": [dict(row) for row in types],
            "last_seen": last_seen,
        }

    # =========================================================
    # ПРОСМОТР БАЗЫ
    # =========================================================

    def get_vehicles(
            self,
            search=None,
            country_code=None,
            vehicle_type=None,
            limit=500,
            offset=0,
    ):
        """
        Возвращает список автомобилей для таблицы базы данных.

        search ищет по номеру, стране и региону.
        """
        conditions = []
        params = []

        if search:
            query = f"%{str(search).strip()}%"
            conditions.append(
                "(v.number LIKE ? OR v.country LIKE ? OR "
                "v.region LIKE ? OR v.region_code LIKE ?)"
            )
            params.extend([query, query, query, query])

        if country_code:
            conditions.append("v.country_code = ?")
            params.append(country_code)

        if vehicle_type:
            conditions.append("v.vehicle_type = ?")
            params.append(vehicle_type)

        where = (
            "WHERE " + " AND ".join(conditions)
            if conditions
            else ""
        )

        with self._connect() as connection:
            total = connection.execute(
                f"SELECT COUNT(*) AS count FROM vehicles v {where}",
                params,
            ).fetchone()["count"]

            rows = connection.execute(
                f"""
                SELECT v.*,
                       COUNT(o.id) AS observations_count
                FROM vehicles v
                LEFT JOIN observations o ON o.vehicle_id = v.id
                {where}
                GROUP BY v.id
                ORDER BY v.last_seen DESC, v.id DESC
                LIMIT ? OFFSET ?
                """,
                [*params, int(limit), int(offset)],
            ).fetchall()

        return {
            "items": [dict(row) for row in rows],
            "total": total,
        }

    def get_vehicle(self, vehicle_id):
        with self._connect() as connection:
            vehicle = connection.execute(
                "SELECT * FROM vehicles WHERE id = ?",
                (vehicle_id,),
            ).fetchone()

            if vehicle is None:
                return None

            observations = connection.execute(
                """
                SELECT *
                FROM observations
                WHERE vehicle_id = ?
                ORDER BY observed_at DESC, id DESC
                """,
                (vehicle_id,),
            ).fetchall()

        data = dict(vehicle)
        data["observations"] = [dict(row) for row in observations]
        return data

    def delete_vehicle(self, vehicle_id):
        with self._connect() as connection:
            connection.execute(
                "DELETE FROM observations WHERE vehicle_id = ?",
                (vehicle_id,),
            )
            connection.execute(
                "DELETE FROM vehicles WHERE id = ?",
                (vehicle_id,),
            )

    # =========================================================
    # ОЧИСТКА И ЭКСПОРТ
    # =========================================================

    def get_database_summary(self):
        with self._connect() as connection:
            vehicles = connection.execute(
                "SELECT COUNT(*) AS count FROM vehicles"
            ).fetchone()["count"]

            observations = connection.execute(
                "SELECT COUNT(*) AS count FROM observations"
            ).fetchone()["count"]

            processed_files = connection.execute(
                "SELECT COUNT(*) AS count FROM processed_files"
            ).fetchone()["count"]

        return {
            "vehicles": vehicles,
            "observations": observations,
            "processed_files": processed_files,
        }

    def clear_database(self):
        """Полностью очищает базу: машины, наблюдения и историю файлов."""
        summary = self.get_database_summary()

        with self._connect() as connection:
            connection.execute("DELETE FROM observations")
            connection.execute("DELETE FROM vehicles")
            connection.execute("DELETE FROM processed_files")
            try:
                connection.execute(
                    "DELETE FROM sqlite_sequence "
                    "WHERE name IN ('vehicles', 'observations')"
                )
            except sqlite3.OperationalError:
                pass

        return summary

    def export_vehicles_csv(self, csv_path):
        import csv

        data = self.get_vehicles(limit=1_000_000)

        with open(csv_path, "w", encoding="utf-8-sig", newline="") as file:
            writer = csv.writer(file, delimiter=";")
            writer.writerow([
                "ID",
                "Номер",
                "Страна",
                "Код страны",
                "Тип",
                "Регион",
                "Код региона",
                "Первый раз",
                "Последний раз",
                "Наблюдений",
            ])

            for vehicle in data["items"]:
                writer.writerow([
                    vehicle["id"],
                    vehicle["number"],
                    vehicle["country"],
                    vehicle["country_code"],
                    vehicle["vehicle_type"],
                    vehicle["region"],
                    vehicle["region_code"],
                    vehicle["first_seen"],
                    vehicle["last_seen"],
                    vehicle["observations_count"],
                ])

        return len(data["items"])

    def get_database_path(self):
        return self.db_path

    def get_belarus_regions_statistics(self):
        """
        Возвращает детализированную статистику по Беларуси:
        - Распределение по регионам (0-8)
        - Количество старых номеров (TYPE_OLD / 'old')
        - Количество номеров временного ввоза (TYPE_TEMPORARY / 'temporary')
        - Общее количество белорусских номеров
        """
        with self._connect() as connection:
            # 1. Общее количество номеров Беларуси
            total_by = connection.execute(
                "SELECT COUNT(*) AS count FROM vehicles WHERE country_code = 'BY'"
            ).fetchone()["count"]

            # 2. Статистика по кодам регионов
            region_rows = connection.execute(
                """
                SELECT region_code, COUNT(*) AS count
                FROM vehicles
                WHERE country_code = 'BY' AND region_code IS NOT NULL
                GROUP BY region_code
                """
            ).fetchall()
            regions = {str(row["region_code"]): row["count"] for row in region_rows}

            # 3. Старые номера
            old_count = connection.execute(
                """
                SELECT COUNT(*) AS count
                FROM vehicles
                WHERE country_code = 'BY' AND vehicle_type = 'old'
                """
            ).fetchone()["count"]

            # 4. Номера временного ввоза
            temp_count = connection.execute(
                """
                SELECT COUNT(*) AS count
                FROM vehicles
                WHERE country_code = 'BY' AND vehicle_type = 'temporary'
                """
            ).fetchone()["count"]

        return {
            "total": total_by,
            "regions": regions,
            "old_count": old_count,
            "temporary_count": temp_count,
        }