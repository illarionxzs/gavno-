"""Страница «О системе»: состояние окружения и справка."""

from __future__ import annotations

import importlib.metadata
import importlib.util
import sys
import tkinter as tk
from pathlib import Path

from app_paths import MODELS_DIR
from processing.analyzer import DEFAULT_CROPS_DIR, DEFAULT_IMAGES_DIR, PROJECT_ROOT
from storage.database import DEFAULT_DB_PATH

from .theme import COLORS, font
from .widgets import Card, FlatButton, PageHeader, ScrollableFrame, open_path, short_path


class AboutPage(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=COLORS["bg"])
        self.app = app
        self._rows = {}

        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        header = PageHeader(
            self,
            "О системе",
            "PlateVision — лабораторный макет автоматизированного "
            "распознавания автомобильных номеров.",
        )
        header.grid(row=0, column=0, sticky="ew", pady=(0, 16))

        FlatButton(
            header.actions, text="Проверить снова",
            command=self.refresh, kind="secondary", icon="↻",
        ).pack(side="right")

        scroll = ScrollableFrame(self, bg=COLORS["bg"])
        scroll.grid(row=1, column=0, sticky="nsew")
        self.scroll = scroll
        self.inner = scroll.inner
        self.inner.columnconfigure(0, weight=3)
        self.inner.columnconfigure(1, weight=2)

        self._build_about()
        self._build_environment()
        self._build_guide()
        self._build_paths()

        self.refresh()

    # =================================================================
    # БЛОКИ
    # =================================================================

    def _build_about(self):
        card = Card(self.inner, padding=20)
        card.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))

        top = tk.Frame(card.body, bg=COLORS["surface"])
        top.pack(fill="x")

        mark = tk.Canvas(
            top, width=46, height=46, bg=COLORS["surface"],
            highlightthickness=0,
        )
        mark.pack(side="left")
        mark.create_oval(1, 1, 45, 45, fill=COLORS["accent"], outline="")
        mark.create_text(
            23, 23, text="P", fill="#FFFFFF", font=font(20, "bold"),
        )

        title_box = tk.Frame(top, bg=COLORS["surface"])
        title_box.pack(side="left", padx=(14, 0))

        tk.Label(
            title_box, text="PlateVision", bg=COLORS["surface"],
            fg=COLORS["text"], font=font(17, "bold"), anchor="w",
        ).pack(anchor="w")
        tk.Label(
            title_box,
            text="Контроль автотранспорта по номерным знакам · v1.0",
            bg=COLORS["surface"], fg=COLORS["muted"],
            font=font(9), anchor="w",
        ).pack(anchor="w", pady=(2, 0))

        description = (
            "Приложение принимает фотографии автомобилей, находит номерной "
            "знак, распознаёт текст, определяет страну, регион и назначение "
            "транспортного средства, после чего сохраняет запись в локальную "
            "базу данных SQLite. Вся аналитика доступна в разделе «Статистика»."
        )
        tk.Label(
            card.body, text=description, bg=COLORS["surface"],
            fg=COLORS["text_soft"], font=font(9),
            justify="left", anchor="w", wraplength=980,
        ).pack(fill="x", pady=(14, 0))

        features = [
            "Пакетная обработка фотографий и папок",
            "Распознавание BY, RU и KZ номеров",
            "Определение региона и спецназначения",
            "Просмотр, поиск, экспорт и очистка базы",
        ]
        feature_row = tk.Frame(card.body, bg=COLORS["surface"])
        feature_row.pack(fill="x", pady=(14, 0))
        feature_row.columnconfigure(0, weight=1)
        feature_row.columnconfigure(1, weight=1)

        for index, text in enumerate(features):
            chip = tk.Frame(feature_row, bg=COLORS["surface_alt"])
            chip.grid(
                row=index // 2, column=index % 2,
                sticky="ew", padx=(0, 8), pady=3,
            )
            tk.Label(
                chip, text="✓", bg=COLORS["surface_alt"],
                fg=COLORS["success"], font=font(9, "bold"),
            ).pack(side="left", padx=(9, 3), pady=5)
            tk.Label(
                chip, text=text, bg=COLORS["surface_alt"],
                fg=COLORS["text_soft"], font=font(8),
            ).pack(side="left", padx=(0, 9), pady=5)

    def _build_environment(self):
        card = Card(self.inner, padding=18)
        card.grid(row=1, column=0, sticky="nsew", padx=(0, 14), pady=(0, 14))

        tk.Label(
            card.body, text="Состояние окружения", bg=COLORS["surface"],
            fg=COLORS["text"], font=font(11, "bold"), anchor="w",
        ).pack(anchor="w")
        tk.Label(
            card.body,
            text="Компоненты, необходимые для распознавания номеров",
            bg=COLORS["surface"], fg=COLORS["muted"],
            font=font(8), anchor="w",
        ).pack(anchor="w", pady=(3, 12))

        for key, title in [
            ("python", "Python"),
            ("opencv", "OpenCV"),
            ("numpy", "NumPy"),
            ("rapidocr", "RapidOCR"),
            ("ultralytics", "Ultralytics YOLO"),
            ("sqlite", "SQLite"),
            ("model_plate", "Модель детектора"),
            ("model_alt", "Альтернативная модель"),
        ]:
            self._rows[key] = self._status_row(card.body, title)

        self.summary_label = tk.Label(
            card.body, text="", bg=COLORS["surface_alt"],
            fg=COLORS["text_soft"], font=font(8),
            justify="left", anchor="w", padx=12, pady=10,
            wraplength=540,
        )
        self.summary_label.pack(fill="x", pady=(12, 0))

    def _status_row(self, parent, title):
        row = tk.Frame(parent, bg=COLORS["surface"])
        row.pack(fill="x", pady=3)

        dot = tk.Canvas(
            row, width=8, height=8, bg=COLORS["surface"],
            highlightthickness=0,
        )
        dot.create_oval(0, 0, 8, 8, fill=COLORS["muted_light"], outline="")
        dot.pack(side="left", pady=(4, 0))

        tk.Label(
            row, text=title, bg=COLORS["surface"], fg=COLORS["text_soft"],
            font=font(9), anchor="w",
        ).pack(side="left", padx=(8, 0))

        value = tk.Label(
            row, text="—", bg=COLORS["surface"], fg=COLORS["muted"],
            font=font(8), anchor="e",
        )
        value.pack(side="right")
        return {"dot": dot, "value": value}

    def _build_guide(self):
        card = Card(self.inner, padding=18)
        card.grid(row=1, column=1, sticky="nsew", pady=(0, 14))

        tk.Label(
            card.body, text="Как пользоваться", bg=COLORS["surface"],
            fg=COLORS["text"], font=font(11, "bold"), anchor="w",
        ).pack(anchor="w")
        tk.Label(
            card.body, text="Четыре шага от фотографии до отчёта",
            bg=COLORS["surface"], fg=COLORS["muted"],
            font=font(8), anchor="w",
        ).pack(anchor="w", pady=(3, 12))

        steps = [
            ("1", "Загрузите фото",
             "Раздел «Распознавание»: добавьте файлы или целую папку."),
            ("2", "Запустите обработку",
             "Нажмите «Начать распознавание» и дождитесь результата."),
            ("3", "Проверьте базу",
             "В разделе «База данных» доступен поиск и карточка автомобиля."),
            ("4", "Смотрите статистику",
             "Раздел «Статистика» покажет страны, регионы и назначение."),
        ]

        for number, title, text in steps:
            row = tk.Frame(card.body, bg=COLORS["surface"])
            row.pack(fill="x", pady=6)

            circle = tk.Canvas(
                row, width=26, height=26, bg=COLORS["surface"],
                highlightthickness=0,
            )
            circle.pack(side="left", anchor="n")
            circle.create_oval(
                1, 1, 25, 25, fill=COLORS["accent_soft"], outline="",
            )
            circle.create_text(
                13, 13, text=number, fill=COLORS["accent"],
                font=font(9, "bold"),
            )

            text_box = tk.Frame(row, bg=COLORS["surface"])
            text_box.pack(side="left", fill="x", expand=True, padx=(10, 0))

            tk.Label(
                text_box, text=title, bg=COLORS["surface"],
                fg=COLORS["text_soft"], font=font(9, "bold"), anchor="w",
            ).pack(anchor="w")
            tk.Label(
                text_box, text=text, bg=COLORS["surface"],
                fg=COLORS["muted"], font=font(8),
                anchor="w", justify="left", wraplength=330,
            ).pack(anchor="w", pady=(1, 0))

        tk.Frame(card.body, bg=COLORS["border"], height=1).pack(
            fill="x", pady=(10, 10)
        )

        tk.Label(
            card.body,
            text=(
                "Горячие клавиши: F5 — обновить раздел, "
                "Ctrl+1…4 — переключение вкладок."
            ),
            bg=COLORS["surface"], fg=COLORS["muted"],
            font=font(8), anchor="w", justify="left", wraplength=330,
        ).pack(fill="x")

    def _build_paths(self):
        card = Card(self.inner, padding=18)
        card.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(0, 16))

        head = tk.Frame(card.body, bg=COLORS["surface"])
        head.pack(fill="x", pady=(0, 10))

        tk.Label(
            head, text="Расположение данных", bg=COLORS["surface"],
            fg=COLORS["text"], font=font(11, "bold"),
        ).pack(side="left")

        FlatButton(
            head, text="Открыть папку проекта",
            command=lambda: open_path(PROJECT_ROOT),
            kind="secondary", padx=12, pady=7, size=9,
        ).pack(side="right")

        self.path_labels = {}
        for key, title, value in [
            ("root", "Папка проекта", PROJECT_ROOT),
            ("models", "Модели", MODELS_DIR),
            ("db", "База данных", DEFAULT_DB_PATH),
            ("images", "Исходные фотографии", DEFAULT_IMAGES_DIR),
            ("crops", "Вырезанные номера", DEFAULT_CROPS_DIR),
        ]:
            row = tk.Frame(card.body, bg=COLORS["surface"])
            row.pack(fill="x", pady=2)

            tk.Label(
                row, text=title, bg=COLORS["surface"], fg=COLORS["muted"],
                font=font(8), width=20, anchor="w",
            ).pack(side="left")

            label = tk.Label(
                row, text=short_path(value, 110), bg=COLORS["surface"],
                fg=COLORS["text_soft"], font=font(8), anchor="w",
            )
            label.pack(side="left", fill="x", expand=True)
            self.path_labels[key] = label

    # =================================================================
    # ПРОВЕРКА ОКРУЖЕНИЯ
    # =================================================================

    @staticmethod
    def _module_info(module_name, dist_name=None):
        try:
            spec = importlib.util.find_spec(module_name)
        except Exception:
            spec = None
        if spec is None:
            return False, "не установлено"
        try:
            version = importlib.metadata.version(dist_name or module_name)
        except Exception:
            version = "установлено"
        return True, version

    def _set_row(self, key, ok, text):
        row = self._rows.get(key)
        if not row:
            return
        color = COLORS["success"] if ok else COLORS["danger"]
        row["dot"].itemconfigure(1, fill=color)
        row["value"].configure(
            text=text,
            fg=COLORS["text_soft"] if ok else COLORS["danger"],
        )

    def refresh(self):
        self._set_row("python", True, f"{sys.version_info.major}."
                                       f"{sys.version_info.minor}."
                                       f"{sys.version_info.micro}")

        for key, module, dist in [
            ("opencv", "cv2", "opencv-python"),
            ("numpy", "numpy", "numpy"),
            ("rapidocr", "rapidocr", "rapidocr"),
            ("ultralytics", "ultralytics", "ultralytics"),
            ("sqlite", "sqlite3", None),
        ]:
            ok, version = self._module_info(module, dist)
            self._set_row(key, ok, version)

        model_dir = MODELS_DIR
        primary = model_dir / "license-plate-finetune-v1n.pt"
        alternative = model_dir / "best.pt"

        self._set_row(
            "model_plate", primary.exists(),
            "найдена" if primary.exists() else "файл не найден",
        )
        self._set_row(
            "model_alt", alternative.exists(),
            "найдена" if alternative.exists() else "файл не найден",
        )

        missing = [
            key for key, row in self._rows.items()
            if key != "model_alt"
            and row["value"].cget("fg") == COLORS["danger"]
        ]

        try:
            summary = self.app.db.get_database_summary()
            db_line = (
                f"В базе: {summary['vehicles']} автомобилей, "
                f"{summary['observations']} наблюдений."
            )
        except Exception:
            db_line = "База данных недоступна."

        if missing:
            self.summary_label.configure(
                text=(
                    "Не хватает компонентов для распознавания. "
                    "Установите зависимости командой: pip install -r requirements.txt.\n"
                    + db_line
                ),
                fg=COLORS["danger"],
            )
        else:
            self.summary_label.configure(
                text=(
                    "Все компоненты распознавания на месте. " + db_line
                ),
                fg=COLORS["success"],
            )

    def on_show(self):
        self.refresh()
        self.scroll.scroll_to_top()
