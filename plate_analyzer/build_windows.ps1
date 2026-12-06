# Сборка portable-версии PlateVision для Windows.
# Требуется папка .venv с установленными зависимостями и PyInstaller.

$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) {
    throw "Не найдено виртуальное окружение .venv. Сначала выполните установку зависимостей."
}

Write-Host "== Проверка PyInstaller =="
& $python -c "import PyInstaller; print('PyInstaller', PyInstaller.__version__)"
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller не установлен. Выполните: .venv\Scripts\pip install pyinstaller"
}

Write-Host "== Сборка =="
& $python -m PyInstaller --clean --noconfirm `
    --workpath build `
    --distpath dist `
    PlateVision.spec
if ($LASTEXITCODE -ne 0) {
    throw "Сборка завершилась с ошибкой."
}

$target = Join-Path $PSScriptRoot "dist\PlateVision"
if (-not (Test-Path -LiteralPath (Join-Path $target "PlateVision.exe"))) {
    throw "Не найден dist\PlateVision\PlateVision.exe"
}

Copy-Item -LiteralPath "README.md" -Destination (Join-Path $target "README.md") -Force
if (Test-Path -LiteralPath "РАЗДАЧА.txt") {
    Copy-Item -LiteralPath "РАЗДАЧА.txt" -Destination (Join-Path $target "РАЗДАЧА.txt") -Force
}

Write-Host ""
Write-Host "Готово: $target"
Write-Host "Запуск: dist\PlateVision\PlateVision.exe"
