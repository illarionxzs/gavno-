"""Главное окно приложения: боковая навигация, страницы и статус-бар."""

from __future__ import annotations

import os
import tkinter as tk
from tkinter import messagebox

from storage.database import PlateDatabase
from processing.analyzer import PlateAnalyzer

from .theme import COLORS, font, apply_theme, init_fonts
from .widgets import FlatButton, short_path


APP_TITLE = "PlateVision — видеоаналитика номерных знаков"
APP_VERSION = "1.0"


class NavItem(tk.Frame):
    def __init__(self, master, title, command, badge=None):
        super().__init__(master, bg=COLORS["sidebar"], height=46, cursor="hand2")
        self.pack_propagate(False)
        self._command = command
        self._active = False

        self._bar = tk.Frame(self, bg=COLORS["sidebar"], width=3)
        self._bar.pack(side="left", fill="y")

        self._label = tk.Label(
            self,
            text=title,
            bg=COLORS["sidebar"],
            fg=COLORS["sidebar_text"],
            font=font(10),
            anchor="w",
            padx=14,
            cursor="hand2",
        )
        self._label.pack(side="left", fill="both", expand=True)

        self._badge = None
        if badge is not None:
            self._badge = tk.Label(
                self,
                text=str(badge),
                bg=COLORS["sidebar_hover"],
                fg=COLORS["sidebar_text"],
                font=font(8, "bold"),
                padx=7,
                pady=2,
            )
            self._badge.pack(side="right", padx=(0, 16))

        for widget in (self, self._bar, self._label):
            widget.bind("<Button-1>", self._on_click)
            widget.bind("<Enter>", self._on_enter)
            widget.bind("<Leave>", self._on_leave)

    def _on_click(self, _event=None):
        self._command()

    def _on_enter(self, _event=None):
        if not self._active:
            self.configure(bg=COLORS["sidebar_hover"])
            self._label.configure(bg=COLORS["sidebar_hover"])
            self._bar.configure(bg=COLORS["sidebar_hover"])

    def _on_leave(self, _event=None):
        if not self._active:
            self.configure(bg=COLORS["sidebar"])
            self._label.configure(bg=COLORS["sidebar"])
            self._bar.configure(bg=COLORS["sidebar"])

    def set_active(self, active):
        self._active = bool(active)
        bg = COLORS["sidebar_active"] if active else COLORS["sidebar"]
        self.configure(bg=bg)
        self._label.configure(
            bg=bg,
            fg="#FFFFFF" if active else COLORS["sidebar_text"],
            font=font(10, "bold" if active else "normal"),
        )
        self._bar.configure(
            bg=COLORS["accent"] if active else bg,
        )

    def set_badge(self, value):
        if self._badge is not None:
            self._badge.configure(text=str(value))


class PlateAnalyzerApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title(APP_TITLE)
        self.root.geometry("1400x880")
        self.root.minsize(1180, 740)

        init_fonts(self.root)
        apply_theme(self.root)

        self.db = PlateDatabase()
        self.analyzer = PlateAnalyzer(verbose=False)

        self._build_layout()
        self._build_pages()
        start_page = os.environ.get("PLATEVISION_PAGE", "recognition")
        if start_page not in self.pages:
            start_page = "recognition"
        self.show_page(start_page)
        self.refresh_global()

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.root.bind("<F5>", lambda _e: self._refresh_current())
        self.root.bind("<Control-Key-1>", lambda _e: self.show_page("recognition"))
        self.root.bind("<Control-Key-2>", lambda _e: self.show_page("database"))
        self.root.bind("<Control-Key-3>", lambda _e: self.show_page("statistics"))
        self.root.bind("<Control-Key-4>", lambda _e: self.show_page("about"))

        self._center_window()

    # =================================================================
    # КОМПОНОВКА
    # =================================================================

    def _build_layout(self):
        self.root.columnconfigure(1, weight=1)
        self.root.rowconfigure(0, weight=1)

        self._build_sidebar()

        main = tk.Frame(self.root, bg=COLORS["bg"])
        main.grid(row=0, column=1, sticky="nsew")
        main.columnconfigure(0, weight=1)
        main.rowconfigure(0, weight=1)

        self.container = tk.Frame(main, bg=COLORS["bg"])
        self.container.grid(row=0, column=0, sticky="nsew", padx=28, pady=(22, 10))
        self.container.columnconfigure(0, weight=1)
        self.container.rowconfigure(0, weight=1)

        self._build_statusbar(main)

    def _build_sidebar(self):
        sidebar = tk.Frame(self.root, bg=COLORS["sidebar"], width=238)
        sidebar.grid(row=0, column=0, sticky="ns")
        sidebar.grid_propagate(False)

        # --- логотип ---------------------------------------------------
        logo = tk.Frame(sidebar, bg=COLORS["sidebar"])
        logo.pack(fill="x", padx=22, pady=(24, 18))

        mark = tk.Canvas(
            logo, width=38, height=38, bg=COLORS["sidebar"],
            highlightthickness=0,
        )
        mark.pack(side="left")
        mark.create_oval(1, 1, 37, 37, fill=COLORS["accent"], outline="")
        mark.create_text(
            19, 19, text="P", fill="#FFFFFF",
            font=font(16, "bold"),
        )

        names = tk.Frame(logo, bg=COLORS["sidebar"])
        names.pack(side="left", padx=(11, 0))
        tk.Label(
            names, text="PLATE", bg=COLORS["sidebar"], fg="#FFFFFF",
            font=font(14, "bold"),
        ).pack(anchor="w")
        tk.Label(
            names, text="VISION", bg=COLORS["sidebar"], fg=COLORS["accent"],
            font=font(8, "bold"),
        ).pack(anchor="w")

        tk.Label(
            sidebar,
            text="Рабочее место видеоаналитики",
            bg=COLORS["sidebar"],
            fg=COLORS["sidebar_muted"],
            font=font(8),
            anchor="w",
        ).pack(fill="x", padx=22, pady=(0, 24))

        tk.Frame(sidebar, bg="#1A2638", height=1).pack(fill="x", padx=22)

        tk.Label(
            sidebar, text="РАЗДЕЛЫ", bg=COLORS["sidebar"],
            fg=COLORS["sidebar_muted"], font=font(8, "bold"), anchor="w",
        ).pack(fill="x", padx=25, pady=(18, 8))

        self.nav_items = {}
        nav_specs = [
            ("recognition", "Распознавание"),
            ("database", "База данных"),
            ("statistics", "Статистика"),
            ("about", "О системе"),
        ]
        for key, title in nav_specs:
            item = NavItem(
                sidebar, title,
                command=lambda k=key: self.show_page(k),
                badge=0 if key == "database" else None,
            )
            item.pack(fill="x", padx=12, pady=1)
            self.nav_items[key] = item

        # --- нижний блок ----------------------------------------------
        footer = tk.Frame(sidebar, bg=COLORS["sidebar"])
        footer.pack(side="bottom", fill="x", padx=22, pady=20)

        status_line = tk.Frame(footer, bg=COLORS["sidebar"])
        status_line.pack(fill="x", pady=(0, 10))

        self.sidebar_dot = tk.Canvas(
            status_line, width=8, height=8, bg=COLORS["sidebar"],
            highlightthickness=0,
        )
        self.sidebar_dot.create_oval(0, 0, 8, 8, fill=COLORS["success"], outline="")
        self.sidebar_dot.pack(side="left", pady=(3, 0))

        self.sidebar_status = tk.Label(
            status_line, text="Система готова",
            bg=COLORS["sidebar"], fg=COLORS["sidebar_text"], font=font(9),
        )
        self.sidebar_status.pack(side="left", padx=(7, 0))

        tk.Label(
            footer,
            text=f"Лабораторный макет · v{APP_VERSION}",
            bg=COLORS["sidebar"], fg=COLORS["sidebar_muted"], font=font(8),
            anchor="w",
        ).pack(fill="x")

        tk.Label(
            footer,
            text="Python · OpenCV · RapidOCR · SQLite",
            bg=COLORS["sidebar"], fg=COLORS["sidebar_muted"], font=font(8),
            anchor="w",
        ).pack(fill="x", pady=(3, 0))

    def _build_statusbar(self, parent):
        bar = tk.Frame(parent, bg=COLORS["surface"], height=38)
        bar.grid(row=1, column=0, sticky="ew")
        bar.grid_propagate(False)

        tk.Frame(bar, bg=COLORS["border"], height=1).pack(fill="x", side="top")

        inner = tk.Frame(bar, bg=COLORS["surface"])
        inner.pack(fill="both", expand=True, padx=28)

        self.status_left = tk.Label(
            inner,
            text="Готово к работе",
            bg=COLORS["surface"],
            fg=COLORS["muted"],
            font=font(8),
            anchor="w",
        )
        self.status_left.pack(side="left", pady=10)

        self.status_right = tk.Label(
            inner,
            text="",
            bg=COLORS["surface"],
            fg=COLORS["muted"],
            font=font(8),
            anchor="e",
        )
        self.status_right.pack(side="right", pady=10)

        self.status_middle = tk.Label(
            inner,
            text="",
            bg=COLORS["surface"],
            fg=COLORS["muted_light"],
            font=font(8),
            anchor="center",
        )
        self.status_middle.pack(side="left", padx=24, pady=10)

    # =================================================================
    # СТРАНИЦЫ
    # =================================================================

    def _build_pages(self):
        from .recognition_page import RecognitionPage
        from .database_page import DatabasePage
        from .statistics_page import StatisticsPage
        from .about_page import AboutPage

        self.pages = {
            "recognition": RecognitionPage(self.container, self),
            "database": DatabasePage(self.container, self),
            "statistics": StatisticsPage(self.container, self),
            "about": AboutPage(self.container, self),
        }

        for page in self.pages.values():
            page.grid(row=0, column=0, sticky="nsew")

    def show_page(self, key):
        if key not in self.pages:
            return
        self.active_page = key
        for name, item in self.nav_items.items():
            item.set_active(name == key)

        page = self.pages[key]
        page.tkraise()
        if hasattr(page, "on_show"):
            page.on_show()
        self.refresh_global()

    def _refresh_current(self):
        key = getattr(self, "active_page", "recognition")
        page = self.pages.get(key)
        if page and hasattr(page, "on_show"):
            page.on_show()
        self.refresh_global()

    # =================================================================
    # ОБНОВЛЕНИЕ ИНДИКАТОРОВ
    # =================================================================

    def refresh_global(self):
        try:
            summary = self.db.get_database_summary()
        except Exception:
            summary = {"vehicles": 0, "observations": 0, "processed_files": 0}

        self.nav_items["database"].set_badge(summary["vehicles"])

        self.status_right.configure(
            text=(
                f"В базе: {summary['vehicles']} авто · "
                f"{summary['observations']} наблюдений"
            )
        )
        self.status_middle.configure(
            text=f"БД: {short_path(self.db.get_database_path(), 52)}"
        )

    def set_busy(self, busy, message=None):
        if busy:
            self.sidebar_dot.itemconfigure(1, fill=COLORS["warning"])
            self.sidebar_status.configure(text="Идёт обработка…")
            self.status_left.configure(
                text=message or "Распознавание фотографий…",
                fg=COLORS["warning"],
            )
        else:
            self.sidebar_dot.itemconfigure(1, fill=COLORS["success"])
            self.sidebar_status.configure(text="Система готова")
            self.status_left.configure(
                text=message or "Готово к работе",
                fg=COLORS["muted"],
            )

    def set_status_text(self, text):
        self.status_left.configure(text=text)

    # =================================================================
    # ЗАКРЫТИЕ
    # =================================================================

    def _center_window(self):
        self.root.update_idletasks()
        width = self.root.winfo_width()
        height = self.root.winfo_height()
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        x = max((screen_w - width) // 2, 0)
        y = max((screen_h - height) // 2 - 20, 0)
        self.root.geometry(f"+{x}+{y}")

    def on_close(self):
        recognition = self.pages.get("recognition")
        if recognition and getattr(recognition, "is_running", False):
            answer = messagebox.askyesno(
                "Обработка не завершена",
                "Распознавание ещё выполняется. "
                "Прервать обработку и закрыть приложение?",
                parent=self.root,
            )
            if not answer:
                return
            recognition.stop()

        self.root.destroy()

    def run(self):
        self.root.mainloop()
