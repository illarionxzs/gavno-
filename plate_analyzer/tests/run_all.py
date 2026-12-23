"""Запуск всех тестов проекта одной командой.

    .venv\\Scripts\\python.exe tests\\run_all.py
"""

import subprocess
import sys
from pathlib import Path

TESTS = [
    "test_eu_classifiers.py",
    "test_europe.py",
    "test_asia.py",
    "test_strip_net.py",
    "test_formats.py",
    "smoke_check.py",
]
HERE = Path(__file__).resolve().parent

codes = []

for name in TESTS:
    print("=" * 60)
    print("Запуск:", name)
    print("=" * 60)
    completed = subprocess.run(
        [sys.executable, str(HERE / name)],
        cwd=str(HERE.parent),
    )
    codes.append((name, completed.returncode))

print("\n" + "=" * 60)
failed = 0
for name, code in codes:
    print(f"{'OK  ' if code == 0 else 'FAIL'} {name}")
    if code != 0:
        failed += 1

sys.exit(1 if failed else 0)
