@echo off
setlocal
cd /d "%~dp0"

REM Launcher utama (bisa dijadikan target shortcut Desktop)
REM Prioritas: dist_new (update terbaru) lalu dist
if exist "dist_new\MarzukiVideoGenerator\MarzukiVideoGenerator.exe" (
  start "" "dist_new\MarzukiVideoGenerator\MarzukiVideoGenerator.exe"
  exit /b 0
)

if exist "dist\MarzukiVideoGenerator\MarzukiVideoGenerator.exe" (
  start "" "dist\MarzukiVideoGenerator\MarzukiVideoGenerator.exe"
  exit /b 0
)

if exist ".venv\Scripts\pythonw.exe" (
  start "" ".venv\Scripts\pythonw.exe" -m app.main
  exit /b 0
)

if exist ".venv\Scripts\python.exe" (
  start "" ".venv\Scripts\python.exe" -m app.main
  exit /b 0
)

python -m app.main
