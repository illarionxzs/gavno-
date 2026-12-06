"""Пути приложения для обычного запуска и для собранного .exe.

В режиме разработки данные лежат в папке проекта.
В portable-сборке:
  * модели и ресурсы читаются из временной папки PyInstaller (_MEIPASS);
  * база и результаты пишутся рядом с PlateVision.exe;
  * если папка с exe недоступна для записи (например, Program Files),
    используется %LOCALAPPDATA%\\PlateVision.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def _exe_dir() -> Path:
    return Path(sys.executable).resolve().parent


def _is_writable(path: Path) -> bool:
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".platevision_write_test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return True
    except OSError:
        return False


def _writable_root() -> Path:
    if not is_frozen():
        return Path(__file__).resolve().parent

    exe_dir = _exe_dir()
    if _is_writable(exe_dir):
        return exe_dir

    fallback = Path(
        os.environ.get("LOCALAPPDATA") or Path.home()
    ) / "PlateVision"
    fallback.mkdir(parents=True, exist_ok=True)
    return fallback


def _resource_root() -> Path:
    if is_frozen():
        return Path(getattr(sys, "_MEIPASS", _exe_dir()))
    return Path(__file__).resolve().parent


PROJECT_ROOT = _writable_root()
RESOURCE_ROOT = _resource_root()

DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = DATA_DIR / "plates.db"
CROPS_DIR = PROJECT_ROOT / "results" / "plate_detection"
IMAGES_DIR = PROJECT_ROOT / "test_images"

MODELS_DIR = RESOURCE_ROOT / "models" / "license_plate"
