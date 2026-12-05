"""Цвета, шрифты и стили ttk для всего приложения."""

import tkinter as tk
from tkinter import ttk, font as tkfont

COLORS = {
    "bg": "#F4F6FB",
    "surface": "#FFFFFF",
    "surface_alt": "#F8FAFC",
    "surface_sunken": "#EEF2F7",
    "border": "#E3E8F0",
    "border_strong": "#CBD5E1",
    "sidebar": "#0D1728",
    "sidebar_hover": "#17233A",
    "sidebar_active": "#1C2B45",
    "sidebar_text": "#9FB0C8",
    "sidebar_muted": "#5E718C",
    "text": "#0F172A",
    "text_soft": "#334155",
    "muted": "#64748B",
    "muted_light": "#94A3B8",
    "accent": "#2563EB",
    "accent_hover": "#1D4ED8",
    "accent_soft": "#E8F0FE",
    "success": "#0E9F6E",
    "success_soft": "#E3F7EF",
    "warning": "#C2740A",
    "warning_soft": "#FDF1DC",
    "danger": "#D92D20",
    "danger_soft": "#FDECEA",
    "purple": "#7C3AED",
    "purple_soft": "#EFEAFF",
    "cyan": "#0E7490",
    "cyan_soft": "#E0F4F8",
    "chart_grid": "#EDF1F7",
}

FONT_FAMILY = "Segoe UI"
MONO_FAMILY = "Consolas"


def font(size=10, weight="normal", family=None):
    return (family or FONT_FAMILY, size, weight)


def apply_theme(root):
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    root.configure(bg=COLORS["bg"])

    # --- базовые элементы -------------------------------------------
    style.configure(
        ".",
        font=font(10),
        background=COLORS["surface"],
        foreground=COLORS["text"],
        borderwidth=0,
    )
    style.configure("TFrame", background=COLORS["bg"])
    style.configure("Surface.TFrame", background=COLORS["surface"])
    style.configure("TLabel", background=COLORS["bg"], foreground=COLORS["text"])
    style.configure("Surface.TLabel", background=COLORS["surface"])
    style.configure("Muted.TLabel", background=COLORS["surface"],
                    foreground=COLORS["muted"])
    style.configure("TCheckbutton", background=COLORS["surface"],
                    foreground=COLORS["text"], font=font(9))

    # --- таблицы -----------------------------------------------------
    style.configure(
        "Treeview",
        background=COLORS["surface"],
        fieldbackground=COLORS["surface"],
        foreground=COLORS["text"],
        rowheight=36,
        borderwidth=0,
        font=font(10),
    )
    style.configure(
        "Treeview.Heading",
        background=COLORS["surface_alt"],
        foreground=COLORS["muted"],
        relief="flat",
        borderwidth=0,
        font=font(9, "bold"),
        padding=(10, 9),
    )
    style.map(
        "Treeview.Heading",
        background=[("active", COLORS["surface_sunken"])],
        foreground=[("active", COLORS["text_soft"])],
    )
    style.map(
        "Treeview",
        background=[("selected", COLORS["accent_soft"])],
        foreground=[("selected", COLORS["text"])],
    )
    style.layout(
        "Treeview",
        [("Treeview.treearea", {"sticky": "nswe"})],
    )

    # --- поля ввода ---------------------------------------------------
    style.configure(
        "TEntry",
        fieldbackground=COLORS["surface"],
        background=COLORS["surface"],
        foreground=COLORS["text"],
        bordercolor=COLORS["border_strong"],
        lightcolor=COLORS["border_strong"],
        darkcolor=COLORS["border_strong"],
        insertcolor=COLORS["text"],
        padding=8,
    )
    style.map(
        "TEntry",
        bordercolor=[("focus", COLORS["accent"])],
        lightcolor=[("focus", COLORS["accent"])],
        darkcolor=[("focus", COLORS["accent"])],
    )

    style.configure(
        "TCombobox",
        fieldbackground=COLORS["surface"],
        background=COLORS["surface"],
        foreground=COLORS["text"],
        bordercolor=COLORS["border_strong"],
        lightcolor=COLORS["border_strong"],
        darkcolor=COLORS["border_strong"],
        arrowcolor=COLORS["muted"],
        padding=7,
        selectbackground=COLORS["surface"],
        selectforeground=COLORS["text"],
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", COLORS["surface"])],
        background=[("readonly", COLORS["surface"])],
        bordercolor=[("focus", COLORS["accent"])],
        arrowcolor=[("active", COLORS["accent"])],
    )
    root.option_add("*TCombobox*Listbox.font", font(10))
    root.option_add("*TCombobox*Listbox.background", COLORS["surface"])
    root.option_add("*TCombobox*Listbox.foreground", COLORS["text"])
    root.option_add("*TCombobox*Listbox.selectBackground", COLORS["accent_soft"])
    root.option_add("*TCombobox*Listbox.selectForeground", COLORS["text"])

    # --- прокрутка ----------------------------------------------------
    style.configure(
        "Vertical.TScrollbar",
        background=COLORS["surface_sunken"],
        troughcolor=COLORS["surface"],
        bordercolor=COLORS["surface"],
        arrowcolor=COLORS["muted_light"],
        width=10,
        relief="flat",
    )
    style.map(
        "Vertical.TScrollbar",
        background=[("active", COLORS["border_strong"])],
    )

    # --- прогресс -----------------------------------------------------
    style.configure(
        "Accent.Horizontal.TProgressbar",
        troughcolor=COLORS["surface_sunken"],
        background=COLORS["accent"],
        bordercolor=COLORS["surface_sunken"],
        lightcolor=COLORS["accent"],
        darkcolor=COLORS["accent"],
        thickness=8,
    )

    # --- рамки и разделители -----------------------------------------
    style.configure("TSeparator", background=COLORS["border"])
    style.configure(
        "TLEntry",
        fieldbackground=COLORS["surface_alt"],
        bordercolor=COLORS["border"],
        lightcolor=COLORS["border"],
        darkcolor=COLORS["border"],
        padding=8,
    )

    return style


def init_fonts(root):
    """Подбирает читаемые размеры под системный DPI."""
    try:
        scaling = root.winfo_fpixels("1i") / 96.0
    except Exception:
        scaling = 1.0

    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont"):
        try:
            f = tkfont.nametofont(name)
            f.configure(family=FONT_FAMILY, size=max(9, int(10 * min(scaling, 1.3))))
        except Exception:
            pass
