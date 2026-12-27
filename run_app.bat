@echo off
setlocal
cd /d "%~dp0"

REM Prefer local venv if present
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m app.main
) else (
  python -m app.main
)

if errorlevel 1 (
  echo.
  echo [ERROR] Aplikasi keluar dengan error. Pastikan Python dan dependensi terpasang.
  echo Jalankan setup.bat dulu jika belum.
  pause
)
