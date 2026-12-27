@echo off
setlocal
cd /d "%~dp0"

echo === Build EXE (PyInstaller) ===
echo.

if not exist ".venv\Scripts\python.exe" (
  echo [INFO] .venv belum ada. Jalankan setup.bat dulu.
  pause
  exit /b 1
)

".venv\Scripts\python.exe" -m pip install --upgrade pyinstaller

REM Build one-folder app (lebih stabil untuk asset)
".venv\Scripts\python.exe" -m PyInstaller ^
  --noconfirm ^
  --clean ^
  --name "MarzukiVideoGenerator" ^
  --windowed ^
  --add-data "version.json;." ^
  --add-data "notebooks;notebooks" ^
  --add-data "README.md;." ^
  --collect-all edge_tts ^
  app\main.py

if errorlevel 1 (
  echo [ERROR] Build gagal.
  pause
  exit /b 1
)

echo.
echo Build selesai. EXE ada di: dist\MarzukiVideoGenerator\MarzukiVideoGenerator.exe
echo Jalankan create_shortcut.ps1 untuk membuat shortcut Desktop.
pause
