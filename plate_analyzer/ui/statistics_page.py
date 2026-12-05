"""Страница статистики: сводные показатели и диаграммы."""

from __future__ import annotations

import tkinter as tk

from statistics.statistics import build_statistics, type_label

from .theme import COLORS, font
from .widgets import BarChart, Card, FlatButton, KpiCard, PageHeader, ScrollableFrame, format_datetime


COUNTRY_COLORS = {
    "BY": COLORS["accent"],
    "RU": COLORS["purple"],
    "KZ": COLORS["warning"],
}


class StatisticsPage(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=COLORS["bg"])
        self.app = app
        self.db = app.db

        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        self._build_header()

        self.scroll = ScrollableFrame(self, bg=COLORS["bg"])
        self.scroll.grid(row=1, column=0, sticky="nsew")
        self.inner = self.scroll.inner
        self.inner.columnconfigure(0, weight=1)

        self._build_kpi()
        self._build_empty_banner()
        self._build_geo_section()
        self._build_types_section()
        self._build_belarus_section()
        self._build_footer_note()

    # =================================================================
    # КАРКАС
    # =================================================================

    def _build_header(self):
        header = PageHeader(
            self,
            "Статистика",
            "Сводные показатели по уникальным автомобилям и всем "
            "зафиксированным наблюдениям.",
        )
        header.grid(row=0, column=0, sticky="ew", pady=(0, 16))

        FlatButton(
            header.actions, text="Обновить", command=self.refresh,
            kind="secondary", icon="↻",
        ).pack(side="right")

    def _build_kpi(self):
        row = tk.Frame(self.inner, bg=COLORS["bg"])
        row.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        for index in range(4):
            row.columnconfigure(index, weight=1)

        self.kpi_total = KpiCard(
            row, "Всего машин", "0", "уникальных номеров",
            accent=COLORS["accent"], icon="◉",
        )
        self.kpi_total.grid(row=0, column=0, sticky="nsew", padx=(0, 12))

        self.kpi_observations = KpiCard(
            row, "Наблюдений", "0", "зафиксированных появлений",
            accent=COLORS["cyan"], icon="◎",
        )
        self.kpi_observations.grid(row=0, column=1, sticky="nsew", padx=(0, 12))

        self.kpi_government = KpiCard(
            row, "Гос. службы", "0", "полиция, армия, дипкорпус",
            accent=COLORS["purple"], icon="◆",
        )
        self.kpi_government.grid(row=0, column=2, sticky="nsew", padx=(0, 12))

        self.kpi_special = KpiCard(
            row, "Спец. назначение", "0", "включая такси и транзит",
            accent=COLORS["warning"], icon="◇",
        )
        self.kpi_special.grid(row=0, column=3, sticky="nsew")

    def _build_empty_banner(self):
        self.empty_banner = Card(self.inner, padding=16)
        self.empty_banner.grid(row=1, column=0, sticky="ew", pady=(0, 16))

        inner = self.empty_banner.body
        left = tk.Frame(inner, bg=COLORS["surface"])
        left.pack(side="left", fill="x", expand=True)

        tk.Label(
            left, text="В базе пока нет данных",
            bg=COLORS["surface"], fg=COLORS["text"],
            font=font(11, "bold"), anchor="w",
        ).pack(anchor="w")
        tk.Label(
            left,
            text="Добавьте фотографии на вкладке «Распознавание» — "
                 "статистика посчитается автоматически.",
            bg=COLORS["surface"], fg=COLORS["muted"],
            font=font(9), anchor="w",
        ).pack(anchor="w", pady=(3, 0))

        FlatButton(
            inner, text="Перейти к распознаванию",
            command=lambda: self.app.show_page("recognition"),
            kind="primary", padx=14, pady=8, size=9,
        ).pack(side="right")

    def _chart_card(self, parent, title, subtitle=""):
        card = Card(parent, padding=16)
        head = tk.Frame(card.body, bg=COLORS["surface"])
        head.pack(fill="x", pady=(0, 12))

        tk.Label(
            head, text=title, bg=COLORS["surface"],
            fg=COLORS["text"], font=font(11, "bold"), anchor="w",
        ).pack(anchor="w")
        if subtitle:
            tk.Label(
                head, text=subtitle, bg=COLORS["surface"],
                fg=COLORS["muted"], font=font(8), anchor="w",
            ).pack(anchor="w", pady=(3, 0))

        chart = BarChart(card.body, height=180)
        chart.pack(fill="x")
        return card, chart

    def _build_geo_section(self):
        row = tk.Frame(self.inner, bg=COLORS["bg"])
        row.grid(row=2, column=0, sticky="ew", pady=(0, 16))
        row.columnconfigure(0, weight=1)
        row.columnconfigure(1, weight=1)

        self.countries_card, self.countries_chart = self._chart_card(
            row, "Страны", "Распределение уникальных номеров по странам",
        )
        self.countries_card.grid(row=0, column=0, sticky="nsew", padx=(0, 12))

        self.regions_card, self.regions_chart = self._chart_card(
            row, "Топ регионов", "Наиболее часто встречающиеся регионы",
        )
        self.regions_card.grid(row=0, column=1, sticky="nsew")

    def _build_types_section(self):
        row = tk.Frame(self.inner, bg=COLORS["bg"])
        row.grid(row=3, column=0, sticky="ew", pady=(0, 16))
        row.columnconfigure(0, weight=3)
        row.columnconfigure(1, weight=2)

        self.types_card, self.types_chart = self._chart_card(
            row, "Назначение автомобилей",
            "Тип номера, определённый классификатором",
        )
        self.types_card.grid(row=0, column=0, sticky="nsew", padx=(0, 12))

        groups_card = Card(row, padding=16)
        groups_card.grid(row=0, column=1, sticky="nsew")

        tk.Label(
            groups_card.body, text="Категории",
            bg=COLORS["surface"], fg=COLORS["text"],
            font=font(11, "bold"), anchor="w",
        ).pack(anchor="w")
        tk.Label(
            groups_card.body, text="Гражданские и служебные номера",
            bg=COLORS["surface"], fg=COLORS["muted"],
            font=font(8), anchor="w",
        ).pack(anchor="w", pady=(3, 12))

        self.groups_box = tk.Frame(groups_card.body, bg=COLORS["surface"])
        self.groups_box.pack(fill="both", expand=True)

        tk.Frame(
            groups_card.body, bg=COLORS["border"], height=1,
        ).pack(fill="x", pady=(12, 10))

        self.special_note = tk.Label(
            groups_card.body, text="",
            bg=COLORS["surface"], fg=COLORS["muted"],
            font=font(8), justify="left", anchor="w", wraplength=330,
        )
        self.special_note.pack(fill="x")

    def _build_belarus_section(self):
        card, self.belarus_chart = self._chart_card(
            self.inner,
            "Регионы Беларуси",
            "Количество номеров по коду региона: 1–7 области, 7–8 Минск, 0 спецтранспорт",
        )
        card.grid(row=4, column=0, sticky="ew", pady=(0, 16))
        self.belarus_card = card

    def _build_footer_note(self):
        tk.Label(
            self.inner,
            text=(
                "Статистика считается по уникальным номерам в базе. "
                "Число наблюдений показывает, сколько раз автомобиль "
                "встречался на загруженных фотографиях."
            ),
            bg=COLORS["bg"], fg=COLORS["muted_light"],
            font=font(8), anchor="w", justify="left",
        ).grid(row=5, column=0, sticky="ew", pady=(0, 18))

    # =================================================================
    # ОБНОВЛЕНИЕ
    # =================================================================

    def refresh(self):
        try:
            stats = build_statistics(self.db)
        except Exception:
            stats = {
                "total": 0, "observations": 0, "countries": [],
                "countries_count": 0, "top_regions": [], "types": [],
                "groups": [], "belarus_regions": [],
                "government_count": 0, "government_share": 0,
                "special_count": 0, "special_share": 0,
                "last_seen": None,
            }

        total = stats["total"]

        self.kpi_total.set_value(total)
        self.kpi_observations.set_value(
            stats["observations"],
            f"в среднем {stats['observations'] / total:.1f} на машину"
            if total else "зафиксированных появлений",
        )
        self.kpi_government.set_value(
            stats["government_count"],
            f"{stats['government_share']}% от всех номеров",
        )
        self.kpi_special.set_value(
            stats["special_count"],
            f"{stats['special_share']}% от всех номеров",
        )

        if total:
            self.empty_banner.grid_remove()
        else:
            self.empty_banner.grid()

        self.countries_chart.set_data(
            [
                {
                    "label": f"{item['country']} ({item['country_code']})",
                    "value": item["count"],
                    "color": COUNTRY_COLORS.get(
                        item["country_code"], COLORS["muted"],
                    ),
                }
                for item in stats["countries"]
            ],
            "В базе пока нет автомобилей",
        )

        self.regions_chart.set_data(
            [
                {
                    "label": (
                        f"[{item['country_code']}] "
                        f"{item['region']}"
                        + (f" · {item['region_code']}"
                           if item["region_code"] else "")
                    ),
                    "value": item["count"],
                    "color": COUNTRY_COLORS.get(
                        item["country_code"], COLORS["accent"],
                    ),
                }
                for item in stats["top_regions"]
            ],
            "Регионы ещё не определены",
        )

        type_colors = {
            "passenger": COLORS["accent"],
            "truck": COLORS["cyan"],
            "police": COLORS["purple"],
            "military_special": "#6D28D9",
            "taxi": COLORS["warning"],
            "temporary": "#B45309",
            "diplomatic": "#7E22CE",
            "old": COLORS["muted"],
        }
        self.types_chart.set_data(
            [
                {
                    "label": item["label"],
                    "value": item["count"],
                    "color": type_colors.get(item["code"], COLORS["accent"]),
                }
                for item in stats["types"]
            ],
            "Типы номеров ещё не определены",
        )

        self._fill_groups(stats["groups"])

        self.special_note.configure(
            text=(
                "Номера государственных служб: полиция, военные, "
                "дипломатические и консульские. Служебные и временные: "
                "такси, транзит, временный ввоз. "
                f"Всего специальных: {stats['special_count']} "
                f"({stats['special_share']}%)."
            )
        )

        self.belarus_chart.set_data(
            [
                {
                    "label": f"{item['region_code']} · {item['region']}",
                    "value": item["count"],
                    "color": COLORS["danger"]
                    if item["region_code"] == "0"
                    else COLORS["accent"],
                }
                for item in stats["belarus_regions"]
            ],
            "Нет белорусских номеров",
        )

        if stats["last_seen"]:
            self.app.set_status_text(
                f"Статистика обновлена · последнее наблюдение "
                f"{format_datetime(stats['last_seen'])}"
            )

    def _fill_groups(self, groups):
        for child in self.groups_box.winfo_children():
            child.destroy()

        colors = {
            "civil": COLORS["accent"],
            "service": COLORS["warning"],
            "special": COLORS["purple"],
            "unknown": COLORS["muted"],
        }

        if not groups:
            tk.Label(
                self.groups_box, text="Пока нет данных",
                bg=COLORS["surface"], fg=COLORS["muted_light"],
                font=font(9), anchor="w",
            ).pack(anchor="w")
            return

        for group in groups:
            row = tk.Frame(self.groups_box, bg=COLORS["surface"])
            row.pack(fill="x", pady=5)

            dot = tk.Canvas(
                row, width=8, height=8, bg=COLORS["surface"],
                highlightthickness=0,
            )
            dot.create_oval(
                0, 0, 8, 8,
                fill=colors.get(group["code"], COLORS["accent"]),
                outline="",
            )
            dot.pack(side="left", pady=(4, 0))

            tk.Label(
                row, text=group["label"], bg=COLORS["surface"],
                fg=COLORS["text_soft"], font=font(9), anchor="w",
            ).pack(side="left", padx=(8, 0))

            tk.Label(
                row, text=f"{group['count']}  ·  {group['share']}%",
                bg=COLORS["surface"], fg=COLORS["text"],
                font=font(9, "bold"), anchor="e",
            ).pack(side="right")

    def on_show(self):
        self.refresh()
        self.scroll.scroll_to_top()
