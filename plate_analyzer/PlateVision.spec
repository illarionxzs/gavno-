# -*- mode: python ; coding: utf-8 -*-
"""Сборка portable-версии PlateVision для Windows.

Запуск:
    .venv\Scripts\python.exe -m PyInstaller --clean --noconfirm PlateVision.spec

Результат: dist/PlateVision/PlateVision.exe
"""

from pathlib import Path
import importlib.util

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

root = Path(SPECPATH)

datas = [
    (
        str(root / "models" / "license_plate" / "license-plate-finetune-v1n.pt"),
        "models/license_plate",
    ),
    (
        str(root / "models" / "license_plate" / "best.pt"),
        "models/license_plate",
    ),
    (
        str(root / "models" / "strip_code" / "model.pt"),
        "models/strip_code",
    ),
    (
        str(root / "models" / "strip_code" / "strip_classes.json"),
        "models/strip_code",
    ),
]

# Модели, конфиги и словари RapidOCR / Ultralytics.
datas += collect_data_files("rapidocr")
datas += collect_data_files("ultralytics")

# Torchvision 0.29+ использует расширения _C_stable / image_stable.
# Стандартный hook PyInstaller ищет устаревшие _C / image и пропускает их.
binaries = []
torchvision_spec = importlib.util.find_spec("torchvision")
if torchvision_spec is not None:
    torchvision_dir = Path(torchvision_spec.origin).parent
    for pattern in ("*.pyd", "*.dll"):
        for extension in torchvision_dir.glob(pattern):
            binaries.append((str(extension), "torchvision"))

hiddenimports = collect_submodules("rapidocr") + [
    "app_paths",
    "processing.analyzer",
    "ui.app_window",
    "ui.recognition_page",
    "ui.database_page",
    "ui.statistics_page",
    "ui.about_page",
]

excludes = [
    "paddle",
    "paddleocr",
    "openvino",
    "tensorrt",
    "PyQt5",
    "PyQt6",
    "PySide2",
    "PySide6",
    "IPython",
    "jupyter",
    "notebook",
    "pytest",
]

a = Analysis(
    ["app.py"],
    pathex=[str(root)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="PlateVision",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(root / "assets" / "platevision.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="PlateVision",
)
