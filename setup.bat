@echo off
setlocal
cd /d "%~dp0"

echo === Marzuki Video Generator - Setup ===
echo.

where python >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Python tidak ditemukan di PATH.
  echo Install Python 3.10+ dari https://www.python.org/downloads/
  echo Pastikan centang "Add Python to PATH" saat install.
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo Membuat virtual environment...
  python -m venv .venv
)

echo Menginstall dependensi...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt

echo.
echo Cek FFmpeg...
where ffmpeg >nul 2>nul
if errorlevel 1 (
  echo [PERINGATAN] FFmpeg tidak ditemukan di PATH.
  echo Render lokal butuh FFmpeg. Install dengan salah satu cara:
  echo   winget install Gyan.FFmpeg
  echo   atau download dari https://ffmpeg.org/download.html
  echo Setelah install, buka terminal baru dan pastikan `ffmpeg -version` jalan.
) else (
  ffmpeg -version 2>nul | findstr /i "ffmpeg version"
  echo FFmpeg OK.
)

echo.
echo Setup selesai. Jalankan run_app.bat untuk membuka aplikasi.
pause
