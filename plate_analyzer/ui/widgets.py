"""Переиспользуемые виджеты приложения."""

from __future__ import annotations

import base64
import os
from datetime import datetime, timezone
from pathlib import Path

import tkinter as tk
from tkinter import ttk

from .theme import COLORS, font


# =====================================================================
# КНОПКИ
# =====================================================================

class FlatButton(tk.Label):
    """Плоская кнопка с состояниями и ховером."""

    KINDS = {
        "primary": {
            "bg": COLORS["accent"], "fg": "#FFFFFF",
            "hover": COLORS["accent_hover"], "active": COLORS["accent_hover"],
            "border": None,
        },
        "success": {
            "bg": COLORS["success"], "fg": "#FFFFFF",
            "hover": "#0B8A5F", "active": "#0B8A5F",
            "border": None,
        },
        "danger": {
            "bg": COLORS["danger"], "fg": "#FFFFFF",
            "hover": "#B42318", "active": "#B42318",
            "border": None,
        },
        "danger-soft": {
            "bg": COLORS["danger_soft"], "fg": COLORS["danger"],
            "hover": "#FBD5D1", "active": "#FBD5D1",
            "border": None,
        },
        "secondary": {
            "bg": COLORS["surface"], "fg": COLORS["text_soft"],
            "hover": COLORS["surface_sunken"], "active": COLORS["surface_sunken"],
            "border": COLORS["border_strong"],
        },
        "ghost": {
            "bg": COLORS["surface"], "fg": COLORS["muted"],
            "hover": COLORS["surface_sunken"], "active": COLORS["surface_sunken"],
            "border": None,
        },
        "dark": {
            "bg": COLORS["sidebar_active"], "fg": "#FFFFFF",
            "hover": "#263A5B", "active": "#263A5B",
            "border": None,
        },
    }

    def __init__(
            self,
            master,
            text="",
            command=None,
            kind="primary",
            icon=None,
            padx=16,
            pady=9,
            size=10,
            **kwargs,
    ):
        self._kind = kind
        self._command = command
        self._enabled = True
        config = self.KINDS.get(kind, self.KINDS["primary"])
        border = config["border"]

        super().__init__(
            master,
            text=f"{icon}  {text}".strip() if icon else text,
            bg=config["bg"],
            fg=config["fg"],
            font=font(size, "bold"),
            padx=padx,
            pady=pady,
            cursor="hand2",
            highlightthickness=1 if border else 0,
            highlightbackground=border or config["bg"],
            highlightcolor=border or config["bg"],
            bd=0,
            **kwargs,
        )
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)

    def _on_enter(self, _event=None):
        if self._enabled:
            config = self.KINDS.get(self._kind, self.KINDS["primary"])
            self.configure(bg=config["hover"])

    def _on_leave(self, _event=None):
        if self._enabled:
            config = self.KINDS.get(self._kind, self.KINDS["primary"])
            self.configure(bg=config["bg"])

    def _on_click(self, _event=None):
        if self._enabled and self._command:
            self._command()

    def set_enabled(self, enabled):
        self._enabled = bool(enabled)
        config = self.KINDS.get(self._kind, self.KINDS["primary"])
        if enabled:
            self.configure(
                bg=config["bg"],
                fg=config["fg"],
                cursor="hand2",
            )
        else:
            self.configure(
                bg=COLORS["surface_sunken"],
                fg=COLORS["muted_light"],
                cursor="arrow",
            )

    def set_text(self, text, icon=None):
        self.configure(text=f"{icon}  {text}".strip() if icon else text)


# =====================================================================
# КАРТОЧКИ И ЗАГОЛОВКИ
# =====================================================================

class Card(tk.Frame):
    """Белая карточка с тонкой рамкой."""

    def __init__(self, master, padding=18, bg=None, **kwargs):
        self._bg = bg or COLORS["surface"]
        super().__init__(
            master,
            bg=self._bg,
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            bd=0,
            **kwargs,
        )
        self.body = tk.Frame(self, bg=self._bg)
        self.body.pack(fill="both", expand=True, padx=padding, pady=padding)


class Badge(tk.Label):
    def __init__(
            self,
            master,
            text="",
            fg=None,
            bg=None,
            size=8,
            **kwargs,
    ):
        super().__init__(
            master,
            text=text,
            fg=fg or COLORS["accent"],
            bg=bg or COLORS["accent_soft"],
            font=font(size, "bold"),
            padx=8,
            pady=3,
            **kwargs,
        )


class PageHeader(tk.Frame):
    def __init__(self, master, title, subtitle="", bg=None):
        super().__init__(master, bg=bg or COLORS["bg"])
        self.columnconfigure(0, weight=1)

        text_box = tk.Frame(self, bg=bg or COLORS["bg"])
        text_box.grid(row=0, column=0, sticky="w")

        tk.Label(
            text_box,
            text=title,
            bg=bg or COLORS["bg"],
            fg=COLORS["text"],
            font=font(23, "bold"),
            anchor="w",
        ).pack(anchor="w")

        if subtitle:
            tk.Label(
                text_box,
                text=subtitle,
                bg=bg or COLORS["bg"],
                fg=COLORS["muted"],
                font=font(10),
                anchor="w",
                justify="left",
                wraplength=820,
            ).pack(anchor="w", pady=(5, 0))

        self.actions = tk.Frame(self, bg=bg or COLORS["bg"])
        self.actions.grid(row=0, column=1, sticky="e")


class KpiCard(Card):
    def __init__(self, master, title, value="0", hint="", accent=None, icon=None):
        super().__init__(master, padding=16)
        self._accent = accent or COLORS["accent"]

        top = tk.Frame(self.body, bg=COLORS["surface"])
        top.pack(fill="x")

        self._dot = tk.Canvas(
            top, width=8, height=8, bg=COLORS["surface"],
            highlightthickness=0,
        )
        self._dot.create_oval(0, 0, 8, 8, fill=self._accent, outline="")
        self._dot.pack(side="left", pady=(5, 0))

        tk.Label(
            top,
            text=title.upper(),
            bg=COLORS["surface"],
            fg=COLORS["muted"],
            font=font(8, "bold"),
        ).pack(side="left", padx=(7, 0))

        if icon:
            tk.Label(
                top,
                text=icon,
                bg=COLORS["surface"],
                fg=COLORS["muted_light"],
                font=font(11),
            ).pack(side="right")

        self.value_label = tk.Label(
            self.body,
            text=value,
            bg=COLORS["surface"],
            fg=COLORS["text"],
            font=font(25, "bold"),
            anchor="w",
        )
        self.value_label.pack(anchor="w", pady=(8, 0))

        self.hint_label = tk.Label(
            self.body,
            text=hint,
            bg=COLORS["surface"],
            fg=COLORS["muted"],
            font=font(9),
            anchor="w",
        )
        self.hint_label.pack(anchor="w", pady=(2, 0))

    def set_value(self, value, hint=None):
        self.value_label.configure(text=str(value))
        if hint is not None:
            self.hint_label.configure(text=hint)


# =====================================================================
# ГРАФИКИ
# =====================================================================

class BarChart(tk.Canvas):
    """Простая горизонтальная столбчатая диаграмма без внешних библиотек."""

    def __init__(self, master, height=240, bg=None, **kwargs):
        self._bg = bg or COLORS["surface"]
        super().__init__(
            master,
            bg=self._bg,
            height=height,
            highlightthickness=0,
            bd=0,
            **kwargs,
        )
        self._items = []
        self._empty_text = "Пока нет данных"
        self.bind("<Configure>", self._schedule_redraw)

    def set_data(self, items, empty_text="Пока нет данных"):
        self._items = list(items)
        self._empty_text = empty_text
        rows = max(len(self._items), 1)
        self.configure(height=max(70, rows * 35 + 12))
        self._draw()

    def _schedule_redraw(self, _event=None):
        if getattr(self, "_redraw_job", None):
            self.after_cancel(self._redraw_job)
        self._redraw_job = self.after(40, self._draw)

    def _draw(self):
        self._redraw_job = None
        self.delete("all")
        width = max(self.winfo_width(), 120)
        height = max(self.winfo_height(), 60)

        if not self._items:
            self.create_text(
                width / 2, height / 2,
                text=self._empty_text,
                fill=COLORS["muted_light"],
                font=font(9),
            )
            return

        max_value = max((item.get("value", 0) for item in self._items), default=0)
        if max_value <= 0:
            max_value = 1

        label_width = min(190, max(100, int(width * 0.34)))
        value_width = 54
        bar_start = label_width + 12
        bar_end = width - value_width - 8
        bar_width = max(bar_end - bar_start, 10)
        row_height = 35
        bar_h = 8

        for index, item in enumerate(self._items):
            y = index * row_height + row_height / 2
            label = str(item.get("label", ""))
            if len(label) > 34:
                label = label[:31] + "…"
            value = item.get("value", 0)
            color = item.get("color") or COLORS["accent"]

            self.create_text(
                2, y, text=label,
                anchor="w", fill=COLORS["text_soft"],
                font=font(9),
            )

            self.create_line(
                bar_start, y, bar_end, y,
                width=bar_h, fill=COLORS["chart_grid"],
                capstyle="round",
            )

            length = max(4, (value / max_value) * bar_width)
            self.create_line(
                bar_start, y, bar_start + length, y,
                width=bar_h, fill=color,
                capstyle="round",
            )

            self.create_text(
                width - 2, y,
                text=str(value), anchor="e",
                fill=COLORS["text"], font=font(9, "bold"),
            )


# =====================================================================
# ПРОКРУЧИВАЕМАЯ ОБЛАСТЬ
# =====================================================================

class ScrollableFrame(tk.Frame):
    def __init__(self, master, bg=None, **kwargs):
        self._bg = bg or COLORS["bg"]
        super().__init__(master, bg=self._bg, **kwargs)

        self.canvas = tk.Canvas(
            self, bg=self._bg, highlightthickness=0, bd=0,
        )
        self.scrollbar = ttk.Scrollbar(
            self, orient="vertical", command=self.canvas.yview,
        )
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

        self.inner = tk.Frame(self.canvas, bg=self._bg)
        self._window = self.canvas.create_window(
            (0, 0), window=self.inner, anchor="nw",
        )

        self.inner.bind("<Configure>", self._on_inner_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.bind("<Enter>", self._bind_wheel)
        self.canvas.bind("<Leave>", self._unbind_wheel)

    def _on_inner_configure(self, _event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_configure(self, event):
        self.canvas.itemconfigure(self._window, width=event.width)

    def _bind_wheel(self, _event=None):
        self.canvas.bind_all("<MouseWheel>", self._on_wheel)

    def _unbind_wheel(self, _event=None):
        self.canvas.unbind_all("<MouseWheel>")

    def _on_wheel(self, event):
        self.canvas.yview_scroll(int(-event.delta / 120), "units")

    def scroll_to_top(self):
        self.canvas.yview_moveto(0)


# =====================================================================
# ДИАЛОГИ
# =====================================================================

class ConfirmDialog(tk.Toplevel):
    """Модальное подтверждение опасного действия."""

    def __init__(
            self,
            parent,
            title="Подтвердите действие",
            message="",
            detail="",
            confirm_text="Подтвердить",
            require_phrase=None,
            danger=True,
    ):
        super().__init__(parent)
        self.result = False
        self._phrase = require_phrase
        self._parent = parent

        self.title(title)
        self.configure(bg=COLORS["surface"])
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        accent = COLORS["danger"] if danger else COLORS["accent"]

        stripe = tk.Frame(self, bg=accent, height=4)
        stripe.pack(fill="x")

        body = tk.Frame(self, bg=COLORS["surface"])
        body.pack(fill="both", expand=True, padx=26, pady=22)

        tk.Label(
            body, text=title, bg=COLORS["surface"],
            fg=COLORS["text"], font=font(15, "bold"), anchor="w",
        ).pack(anchor="w")

        if message:
            tk.Label(
                body, text=message, bg=COLORS["surface"],
                fg=COLORS["text_soft"], font=font(10),
                anchor="w", justify="left", wraplength=420,
            ).pack(anchor="w", pady=(12, 0))

        if detail:
            detail_box = tk.Frame(body, bg=COLORS["danger_soft"])
            detail_box.pack(fill="x", pady=(14, 0))
            tk.Label(
                detail_box, text=detail, bg=COLORS["danger_soft"],
                fg=COLORS["danger"], font=font(9),
                anchor="w", justify="left", wraplength=400,
            ).pack(anchor="w", padx=14, pady=10)

        self._entry = None
        if require_phrase:
            tk.Label(
                body,
                text=f'Для подтверждения введите «{require_phrase}»:',
                bg=COLORS["surface"], fg=COLORS["muted"],
                font=font(9), anchor="w",
            ).pack(anchor="w", pady=(18, 6))
            self._entry = ttk.Entry(body, width=32)
            self._entry.pack(anchor="w", fill="x")
            self._entry.bind("<KeyRelease>", self._validate)

        buttons = tk.Frame(body, bg=COLORS["surface"])
        buttons.pack(fill="x", pady=(22, 0))

        FlatButton(
            buttons, text="Отмена", command=self._cancel, kind="secondary",
        ).pack(side="right", padx=(8, 0))

        self._confirm_button = FlatButton(
            buttons, text=confirm_text, command=self._confirm,
            kind="danger" if danger else "primary",
        )
        self._confirm_button.pack(side="right")

        if require_phrase:
            self._confirm_button.set_enabled(False)
            self._entry.focus_set()
        else:
            self._confirm_button.focus_set()

        self.bind("<Escape>", lambda _e: self._cancel())
        self.bind("<Return>", lambda _e: self._confirm_event())

        self.update_idletasks()
        self._center()

    def _center(self):
        width = self.winfo_width()
        height = self.winfo_height()
        parent = self._parent
        try:
            x = parent.winfo_rootx() + (parent.winfo_width() - width) // 2
            y = parent.winfo_rooty() + (parent.winfo_height() - height) // 2
        except Exception:
            x = y = 200
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")

    def _validate(self, _event=None):
        if not self._phrase:
            return
        value = self._entry.get().strip().upper()
        self._confirm_button.set_enabled(value == self._phrase.upper())

    def _confirm_event(self):
        if self._confirm_button._enabled:
            self._confirm()

    def _confirm(self):
        self.result = True
        self.destroy()

    def _cancel(self):
        self.result = False
        self.destroy()

    def show(self):
        self.wait_window()
        return self.result


# =====================================================================
# ИЗОБРАЖЕНИЯ И ФОРМАТИРОВАНИЕ
# =====================================================================

def load_photo(path, max_width, max_height):
    """Читает изображение через OpenCV и возвращает Tk PhotoImage (PNG)."""
    try:
        import cv2
        import numpy as np

        if not path:
            return None

        path = Path(path)
        if not path.exists():
            return None

        data = np.fromfile(str(path), dtype=np.uint8)
        if data.size == 0:
            return None

        image = cv2.imdecode(data, cv2.IMREAD_COLOR)
        if image is None:
            return None

        height, width = image.shape[:2]
        if width <= 0 or height <= 0:
            return None

        scale = min(max_width / width, max_height / height, 1.0)
        if scale < 1.0:
            image = cv2.resize(
                image,
                (max(1, int(width * scale)), max(1, int(height * scale))),
                interpolation=cv2.INTER_AREA,
            )

        success, buffer = cv2.imencode(".png", image)
        if not success:
            return None

        encoded = base64.b64encode(buffer.tobytes()).decode("ascii")
        return tk.PhotoImage(data=encoded)
    except Exception:
        return None


def format_datetime(value):
    if not value:
        return "—"
    try:
        parsed = datetime.strptime(str(value), "%Y-%m-%d %H:%M:%S")
        parsed = parsed.replace(tzinfo=timezone.utc).astimezone()
        return parsed.strftime("%d.%m.%Y %H:%M")
    except Exception:
        return str(value)


def open_path(path):
    try:
        path = Path(path)
        if not path.exists():
            return False
        os.startfile(str(path))  # noqa: S606 — Windows shell open
        return True
    except Exception:
        return False


def short_path(path, limit=60):
    text = str(path)
    if len(text) <= limit:
        return text
    return "…" + text[-(limit - 1):]
