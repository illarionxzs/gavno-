"""Страница базы данных: просмотр, поиск, экспорт и очистка."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from statistics.statistics import TYPE_LABELS, type_label

from .theme import COLORS, font
from .widgets import (
    Badge,
    Card,
    ConfirmDialog,
    FlatButton,
    PageHeader,
    format_datetime,
    load_photo,
    open_path,
    short_path,
)


COUNTRY_FILTERS = {
    "Все страны": None,
    "Беларусь": "BY",
    "Россия": "RU",
    "Казахстан": "KZ",
}

TYPE_FILTERS = {"Все типы": None}
for _code, _label in TYPE_LABELS.items():
    TYPE_FILTERS[_label] = _code


class DatabasePage(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=COLORS["bg"])
        self.app = app
        self.db = app.db
        self._vehicles = []
        self._current_vehicle = None
        self._observations = []
        self._photo = None
        self._search_job = None
        self._country_values = dict(COUNTRY_FILTERS)

        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        self._build_header()
        self._build_filters()
        self._build_content()

    # =================================================================
    # ЗАГОЛОВОК И ФИЛЬТРЫ
    # =================================================================

    def _build_header(self):
        header = PageHeader(
            self,
            "База данных",
            "Просмотр, поиск и управление локальной базой SQLite.",
        )
        header.grid(row=0, column=0, sticky="ew", pady=(0, 16))

        FlatButton(
            header.actions, text="Очистить базу",
            command=self.clear_database, kind="danger-soft",
            icon="⌫",
        ).pack(side="right", padx=(8, 0))

        FlatButton(
            header.actions, text="Экспорт CSV",
            command=self.export_csv, kind="secondary", icon="↓",
        ).pack(side="right")

    def _build_filters(self):
        card = Card(self, padding=14)
        card.grid(row=1, column=0, sticky="ew", pady=(0, 14))

        row = card.body
        row.columnconfigure(0, weight=3)
        row.columnconfigure(1, weight=1)
        row.columnconfigure(2, weight=2)
        row.columnconfigure(3, weight=0)

        def field_label(parent, text):
            return tk.Label(
                parent, text=text, bg=COLORS["surface"],
                fg=COLORS["muted"], font=font(8, "bold"), anchor="w",
            )

        search_box = tk.Frame(row, bg=COLORS["surface"])
        search_box.grid(row=0, column=0, sticky="ew", padx=(0, 12))
        field_label(search_box, "ПОИСК ПО НОМЕРУ, СТРАНЕ ИЛИ РЕГИОНУ").pack(
            anchor="w", pady=(0, 5)
        )
        self.search_var = tk.StringVar()
        self.search_entry = ttk.Entry(search_box, textvariable=self.search_var)
        self.search_entry.pack(fill="x")
        self.search_entry.bind("<KeyRelease>", self._on_search_key)
        self.search_entry.bind("<Return>", lambda _e: self.refresh())

        country_box = tk.Frame(row, bg=COLORS["surface"])
        country_box.grid(row=0, column=1, sticky="ew", padx=(0, 12))
        field_label(country_box, "СТРАНА").pack(anchor="w", pady=(0, 5))
        self.country_var = tk.StringVar(value="Все страны")
        self.country_combo = ttk.Combobox(
            country_box, textvariable=self.country_var,
            values=list(COUNTRY_FILTERS.keys()),
            state="readonly", width=14,
        )
        self.country_combo.pack(fill="x")
        self.country_combo.bind(
            "<<ComboboxSelected>>", lambda _e: self.refresh()
        )

        type_box = tk.Frame(row, bg=COLORS["surface"])
        type_box.grid(row=0, column=2, sticky="ew", padx=(0, 12))
        field_label(type_box, "НАЗНАЧЕНИЕ").pack(anchor="w", pady=(0, 5))
        self.type_var = tk.StringVar(value="Все типы")
        self.type_combo = ttk.Combobox(
            type_box, textvariable=self.type_var,
            values=list(TYPE_FILTERS.keys()),
            state="readonly", width=24,
        )
        self.type_combo.pack(fill="x")
        self.type_combo.bind("<<ComboboxSelected>>", lambda _e: self.refresh())

        reset = FlatButton(
            row, text="Сбросить", command=self.reset_filters,
            kind="secondary", padx=12, pady=9, size=9,
        )
        reset.grid(row=0, column=3, sticky="s")

    # =================================================================
    # ОСНОВНАЯ ЧАСТЬ
    # =================================================================

    def _build_content(self):
        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=0, minsize=350)
        self.rowconfigure(2, weight=1)

        table_card = Card(self, padding=16)
        table_card.grid(row=2, column=0, sticky="nsew", padx=(0, 14))

        head = tk.Frame(table_card.body, bg=COLORS["surface"])
        head.pack(fill="x", pady=(0, 10))

        tk.Label(
            head, text="Автомобили", bg=COLORS["surface"],
            fg=COLORS["text"], font=font(12, "bold"),
        ).pack(side="left")

        self.count_label = tk.Label(
            head, text="", bg=COLORS["surface"],
            fg=COLORS["muted"], font=font(9),
        )
        self.count_label.pack(side="right")

        columns = ("number", "country", "type", "region", "observed", "count")
        self.tree = ttk.Treeview(
            table_card.body, columns=columns, show="headings",
            selectmode="browse",
        )
        specs = {
            "number": ("Номер", 100, "w"),
            "country": ("Страна", 84, "w"),
            "type": ("Назначение", 132, "w"),
            "region": ("Регион", 128, "w"),
            "observed": ("Наблюдение", 106, "w"),
            "count": ("Наблюд.", 76, "center"),
        }
        for key, (title, width, anchor) in specs.items():
            self.tree.heading(key, text=title)
            self.tree.column(key, width=width, anchor=anchor)

        scroll = ttk.Scrollbar(
            table_card.body, orient="vertical", command=self.tree.yview,
        )
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.bind("<Double-1>", lambda _e: self.open_selected_photo())

        self.tree.tag_configure("special", foreground=COLORS["purple"])
        self.tree.tag_configure("service", foreground=COLORS["warning"])
        self.tree.tag_configure("normal", foreground=COLORS["text"])

        self._build_details()

    def _build_details(self):
        card = Card(self, padding=16)
        card.grid(row=2, column=1, sticky="nsew")

        tk.Label(
            card.body, text="Карточка автомобиля", bg=COLORS["surface"],
            fg=COLORS["text"], font=font(12, "bold"),
        ).pack(anchor="w")

        preview = tk.Frame(
            card.body, bg="#0C1524", height=152,
        )
        preview.pack(fill="x", pady=(10, 12))
        preview.pack_propagate(False)

        self.preview_label = tk.Label(
            preview,
            text="Выберите запись\nв таблице",
            bg="#0C1524", fg="#5E718C", font=font(9), justify="center",
        )
        self.preview_label.pack(fill="both", expand=True, padx=6, pady=6)

        self.detail_number = tk.Label(
            card.body, text="—", bg=COLORS["surface"],
            fg=COLORS["text"], font=font(20, "bold"), anchor="w",
        )
        self.detail_number.pack(anchor="w")

        badge_row = tk.Frame(card.body, bg=COLORS["surface"])
        badge_row.pack(anchor="w", pady=(5, 0))
        self.detail_type = Badge(
            badge_row, "—", fg=COLORS["muted"], bg=COLORS["surface_sunken"],
        )
        self.detail_type.pack(side="left")
        self.detail_country = Badge(
            badge_row, "—", fg=COLORS["accent"], bg=COLORS["accent_soft"],
        )
        self.detail_country.pack(side="left", padx=(6, 0))

        meta = tk.Frame(card.body, bg=COLORS["surface"])
        meta.pack(fill="x", pady=(12, 0))
        self.detail_region = self._meta_row(meta, "Регион")
        self.detail_first = self._meta_row(meta, "Первый раз")
        self.detail_last = self._meta_row(meta, "Последний раз")
        self.detail_observations = self._meta_row(meta, "Наблюдений")

        obs_head = tk.Frame(card.body, bg=COLORS["surface"])
        obs_head.pack(fill="x", pady=(14, 6))
        tk.Label(
            obs_head, text="ИСТОРИЯ НАБЛЮДЕНИЙ", bg=COLORS["surface"],
            fg=COLORS["muted"], font=font(8, "bold"),
        ).pack(side="left")

        obs_box = tk.Frame(card.body, bg=COLORS["surface"])
        obs_box.pack(fill="both", expand=True)

        self.observations_list = tk.Listbox(
            obs_box,
            bg=COLORS["surface_alt"],
            fg=COLORS["text_soft"],
            selectbackground=COLORS["accent_soft"],
            selectforeground=COLORS["text"],
            font=font(8),
            bd=0,
            highlightthickness=1,
            highlightbackground=COLORS["border"],
            activestyle="none",
            height=6,
        )
        obs_scroll = ttk.Scrollbar(
            obs_box, orient="vertical", command=self.observations_list.yview,
        )
        self.observations_list.configure(yscrollcommand=obs_scroll.set)
        self.observations_list.pack(side="left", fill="both", expand=True)
        obs_scroll.pack(side="right", fill="y")
        self.observations_list.bind(
            "<Double-1>", lambda _e: self.open_selected_photo()
        )

        actions = tk.Frame(card.body, bg=COLORS["surface"])
        actions.pack(fill="x", pady=(12, 0))

        self.open_button = FlatButton(
            actions, text="Открыть фото", command=self.open_selected_photo,
            kind="secondary", padx=12, pady=7, size=9,
        )
        self.open_button.pack(side="left")
        self.open_button.set_enabled(False)

        self.delete_button = FlatButton(
            actions, text="Удалить", command=self.delete_selected,
            kind="danger-soft", padx=12, pady=7, size=9,
        )
        self.delete_button.pack(side="right")
        self.delete_button.set_enabled(False)

    def _meta_row(self, parent, title):
        row = tk.Frame(parent, bg=COLORS["surface"])
        row.pack(fill="x", pady=2)
        tk.Label(
            row, text=title, bg=COLORS["surface"], fg=COLORS["muted"],
            font=font(8), width=13, anchor="w",
        ).pack(side="left")
        value = tk.Label(
            row, text="—", bg=COLORS["surface"], fg=COLORS["text_soft"],
            font=font(9), anchor="w",
        )
        value.pack(side="left", fill="x", expand=True)
        return value

    # =================================================================
    # ДАННЫЕ
    # =================================================================

    def _on_search_key(self, _event=None):
        if self._search_job:
            self.after_cancel(self._search_job)
        self._search_job = self.after(350, self.refresh)

    def _load_country_filters(self):
        """Обновляет список стран из базы: распознаются не только BY/RU/KZ."""
        mapping = {"Все страны": None}
        try:
            countries = self.db.get_statistics().get("countries", [])
        except Exception:
            countries = []

        for row in countries:
            code = row.get("country_code")
            if not code:
                continue
            name = row.get("country") or code
            mapping[f"{name} ({code})"] = code

        self._country_values = mapping
        current = self.country_var.get()
        self.country_combo.configure(values=list(mapping.keys()))
        if current not in mapping:
            self.country_var.set("Все страны")

    def reset_filters(self):
        self.search_var.set("")
        self.country_var.set("Все страны")
        self.type_var.set("Все типы")
        self.refresh()

    def refresh(self):
        search = self.search_var.get().strip()
        self._load_country_filters()
        country_code = self._country_values.get(self.country_var.get())
        vehicle_type = TYPE_FILTERS.get(self.type_var.get())

        selected_id = None
        selection = self.tree.selection()
        if selection:
            selected_id = selection[0]

        try:
            data = self.db.get_vehicles(
                search=search or None,
                country_code=country_code,
                vehicle_type=vehicle_type,
                limit=500,
            )
        except Exception as exc:
            messagebox.showerror(
                "Ошибка чтения базы",
                f"Не удалось прочитать базу данных:\n{exc}",
                parent=self,
            )
            return

        self._vehicles = data["items"]
        for item in self.tree.get_children():
            self.tree.delete(item)

        for vehicle in self._vehicles:
            group_tag = "normal"
            if vehicle.get("vehicle_type") in (
                "police", "military", "military_special", "diplomatic",
                "consular", "diplomatic_trailer",
            ):
                group_tag = "special"
            elif vehicle.get("vehicle_type") in (
                "taxi", "transit", "temporary", "tractor",
                "dealer", "testing", "professional", "custom", "racing",
            ):
                group_tag = "service"

            self.tree.insert(
                "", "end",
                iid=str(vehicle["id"]),
                values=(
                    vehicle["number"],
                    vehicle["country"],
                    type_label(vehicle.get("vehicle_type")),
                    vehicle.get("region")
                    or (f"код {vehicle['region_code']}"
                        if vehicle.get("region_code") else "—"),
                    format_datetime(vehicle.get("last_seen")),
                    vehicle.get("observations_count", 0),
                ),
                tags=(group_tag,),
            )

        total = data["total"]
        shown = len(self._vehicles)
        self.count_label.configure(
            text=(
                f"Найдено: {total}"
                + (f" · показано: {shown}" if shown < total else "")
            )
        )

        if selected_id and self.tree.exists(selected_id):
            self.tree.selection_set(selected_id)
            self.tree.see(selected_id)
        else:
            self._clear_details()
        self.app.refresh_global()

    def _on_select(self, _event=None):
        selection = self.tree.selection()
        if not selection:
            self._clear_details()
            return

        try_id = int(selection[0])
        try:
            vehicle = self.db.get_vehicle(try_id)
        except Exception:
            vehicle = None

        if vehicle is None:
            self._clear_details()
            return

        self._current_vehicle = vehicle
        self._observations = vehicle.get("observations", [])

        self.detail_number.configure(text=vehicle["number"])
        self.detail_type.configure(
            text=type_label(vehicle.get("vehicle_type")),
            fg=COLORS["purple"], bg=COLORS["purple_soft"],
        )
        self.detail_country.configure(
            text=vehicle["country"],
            fg=COLORS["accent"], bg=COLORS["accent_soft"],
        )
        self.detail_region.configure(text=vehicle.get("region") or "—")
        self.detail_first.configure(text=format_datetime(vehicle.get("first_seen")))
        self.detail_last.configure(text=format_datetime(vehicle.get("last_seen")))
        self.detail_observations.configure(
            text=str(len(self._observations))
        )

        self.observations_list.delete(0, "end")
        for observation in self._observations:
            path = observation.get("image_path") or ""
            self.observations_list.insert(
                "end",
                f"{format_datetime(observation.get('observed_at'))}   "
                f"{Path(path).name}",
            )

        photo_path = (
            self._observations[0].get("image_path")
            if self._observations
            else None
        )
        photo = load_photo(photo_path, 320, 140)
        if photo is not None:
            self._photo = photo
            self.preview_label.configure(image=photo, text="")
        else:
            self._photo = None
            self.preview_label.configure(
                image="", text="Фотография недоступна",
            )

        self.open_button.set_enabled(bool(self._observations))
        self.delete_button.set_enabled(True)

    def _clear_details(self):
        self._current_vehicle = None
        self._observations = []
        self._photo = None
        self.preview_label.configure(image="", text="Выберите запись\nв таблице")
        self.detail_number.configure(text="—")
        self.detail_type.configure(
            text="—", fg=COLORS["muted"], bg=COLORS["surface_sunken"],
        )
        self.detail_country.configure(
            text="—", fg=COLORS["accent"], bg=COLORS["accent_soft"],
        )
        self.detail_region.configure(text="—")
        self.detail_first.configure(text="—")
        self.detail_last.configure(text="—")
        self.detail_observations.configure(text="—")
        self.observations_list.delete(0, "end")
        self.open_button.set_enabled(False)
        self.delete_button.set_enabled(False)

    # =================================================================
    # ДЕЙСТВИЯ
    # =================================================================

    def open_selected_photo(self):
        index = self.observations_list.curselection()
        if index:
            observation = self._observations[index[0]]
        elif self._observations:
            observation = self._observations[0]
        else:
            messagebox.showinfo(
                "Нет фотографии",
                "Для этой записи нет сохранённых наблюдений.",
                parent=self,
            )
            return

        path = observation.get("image_path")
        if path and Path(path).exists():
            open_path(path)
        else:
            messagebox.showwarning(
                "Файл не найден",
                "Исходная фотография не найдена на диске:\n"
                f"{short_path(path, 80)}",
                parent=self,
            )

    def export_csv(self):
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Экспорт базы в CSV",
            defaultextension=".csv",
            initialfile="plate_database.csv",
            filetypes=[("CSV", "*.csv")],
        )
        if not path:
            return

        try:
            count = self.db.export_vehicles_csv(path)
        except Exception as exc:
            messagebox.showerror(
                "Ошибка экспорта", f"Не удалось сохранить файл:\n{exc}",
                parent=self,
            )
            return

        messagebox.showinfo(
            "Экспорт завершён",
            f"Экспортировано записей: {count}\n\n{path}",
            parent=self,
        )

    def delete_selected(self):
        if not self._current_vehicle:
            return

        vehicle = self._current_vehicle
        confirmed = ConfirmDialog(
            self,
            title="Удалить запись?",
            message=(
                f"Автомобиль {vehicle['number']} ({vehicle['country']}) "
                "будет удалён из базы вместе со всей историей наблюдений."
            ),
            detail="Это действие нельзя отменить.",
            confirm_text="Удалить запись",
            danger=True,
        ).show()

        if not confirmed:
            return

        try:
            self.db.delete_vehicle(vehicle["id"])
        except Exception as exc:
            messagebox.showerror(
                "Ошибка удаления", f"Не удалось удалить запись:\n{exc}",
                parent=self,
            )
            return

        self._clear_details()
        self.refresh()
        self.app.refresh_global()

    def clear_database(self):
        recognition = self.app.pages.get("recognition")
        if recognition and getattr(recognition, "is_running", False):
            messagebox.showwarning(
                "Идёт обработка",
                "Дождитесь завершения распознавания или остановите его, "
                "после чего повторите очистку базы.",
                parent=self,
            )
            return

        summary = self.db.get_database_summary()

        if summary["vehicles"] == 0 and summary["observations"] == 0:
            messagebox.showinfo(
                "База уже пуста",
                "В базе данных нет сохранённых автомобилей.",
                parent=self,
            )
            return

        confirmed = ConfirmDialog(
            self,
            title="Полная очистка базы данных",
            message=(
                "Будут безвозвратно удалены все автомобили, наблюдения "
                "и история обработанных файлов. После очистки фотографии "
                "можно будет распознать заново."
            ),
            detail=(
                f"Сейчас в базе: {summary['vehicles']} автомобилей, "
                f"{summary['observations']} наблюдений, "
                f"{summary['processed_files']} обработанных файлов."
            ),
            confirm_text="Очистить базу",
            require_phrase="ОЧИСТИТЬ",
            danger=True,
        ).show()

        if not confirmed:
            return

        try:
            deleted = self.db.clear_database()
        except Exception as exc:
            messagebox.showerror(
                "Ошибка очистки", f"Не удалось очистить базу:\n{exc}",
                parent=self,
            )
            return

        self.refresh()
        self.app.refresh_global()
        self.app.set_status_text("База данных очищена")

        messagebox.showinfo(
            "База очищена",
            "Удалено автомобилей: "
            f"{deleted['vehicles']}\n"
            "Удалено наблюдений: "
            f"{deleted['observations']}",
            parent=self,
        )

    # =================================================================
    # ЖИЗНЕННЫЙ ЦИКЛ
    # =================================================================

    def on_show(self):
        self.refresh()
