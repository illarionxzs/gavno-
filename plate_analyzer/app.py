"""Точка входа в приложение PlateVision.

Запуск графического интерфейса:
    python app.py

Запуск прежнего консольного режима:
    python app.py --console
"""

from __future__ import annotations

import io
import json
import os
import sys
import traceback
from pathlib import Path

from app_paths import DB_PATH, MODELS_DIR, PROJECT_ROOT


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


def _write_text(filename, text):
    try:
        target = Path(PROJECT_ROOT) / filename
        target.write_text(text, encoding="utf-8")
        return target
    except Exception:
        return None


def _run_check():
    """Диагностика для собранного exe: проверяет модели и окружение."""
    lines = [
        f"frozen={getattr(sys, 'frozen', False)}",
        f"project_root={PROJECT_ROOT}",
        f"db_path={DB_PATH}",
        f"models_dir={MODELS_DIR}",
    ]
    try:
        from processing.analyzer import PlateAnalyzer

        analyzer = PlateAnalyzer()
        analyzer.load()
        lines.append("status=OK")
        code = 0
    except Exception:
        lines.append("status=ERROR")
        lines.append(traceback.format_exc())
        code = 1

    text = "\n".join(lines)
    _write_text("selfcheck.txt", text)
    print(text)
    return code


def _run_selftest(argv):
    """
    Пакетная самопроверка: обрабатывает указанное фото без GUI.

    Пример:
        PlateVision.exe --selftest test_images\\photo.jpg
    """
    index = argv.index("--selftest")
    if index + 1 >= len(argv):
        _write_text(
            "selftest.json",
            json.dumps(
                {"status": "error", "error": "не передан путь к фото"},
                ensure_ascii=False,
                indent=2,
            ),
        )
        return 2

    image_path = Path(argv[index + 1])
    payload = {"image": str(image_path)}

    try:
        from processing.analyzer import PlateAnalyzer

        analyzer = PlateAnalyzer()
        result = analyzer.process(image_path)
        payload.update({
            "status": result.status,
            "number": result.number,
            "vehicle_type": result.vehicle_type,
            "result": result.result,
            "crop_path": result.crop_path,
            "error": result.error,
            "db_path": str(DB_PATH),
        })
        code = 0 if result.status == "recognized" else 1
    except Exception:
        payload.update({
            "status": "error",
            "error": traceback.format_exc(),
        })
        code = 1

    text = json.dumps(payload, ensure_ascii=False, indent=2)
    target = _write_text("selftest.json", text)
    print(text)
    if target is not None:
        print(f"\nОтчёт: {target}")
    return code


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    _prepare_stdio()

    if "--selftest" in argv:
        return _run_selftest(argv)

    if "--check" in argv:
        return _run_check()

    if "--console" in argv:
        from main import main as console_main

        console_main()
        return 0

    _enable_dpi_awareness()

    from ui.app_window import PlateAnalyzerApp

    app = PlateAnalyzerApp()
    app.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
