"""Точка входа в приложение PlateVision.

Запуск графического интерфейса:
    python app.py

Запуск прежнего консольного режима:
    python app.py --console
"""

from __future__ import annotations

import io
import os
import sys


def _prepare_stdio():
    """pythonw.exe не имеет консоли — подменяем стандартные потоки."""
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")
    if sys.stdin is None:
        sys.stdin = io.StringIO("")


def _enable_dpi_awareness():
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    _prepare_stdio()

    if "--console" in argv:
        from main import main as console_main

        console_main()
        return

    _enable_dpi_awareness()

    from ui.app_window import PlateAnalyzerApp

    app = PlateAnalyzerApp()
    app.run()


if __name__ == "__main__":
    main()
