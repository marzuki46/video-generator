@echo off
setlocal
cd /d "%~dp0"

echo === Install/Clone repo terkait produksi video ===
echo Repo akan disimpan di folder: repos\
echo.

where git >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Git tidak ditemukan. Install Git dulu: https://git-scm.com/downloads
  pause
  exit /b 1
)

if not exist "repos" mkdir repos
cd repos

REM --- Core / paling relevan (ringan-sedang) ---
call :clone https://github.com/huggingface/diffusers.git diffusers
call :clone https://github.com/rany2/edge-tts.git edge-tts
call :clone https://github.com/Zulko/moviepy.git moviepy
call :clone https://github.com/jiaaro/pydub.git pydub
call :clone https://github.com/openai/whisper.git whisper

REM --- Pipeline animasi / image gen (besar, opsional tapi berguna) ---
call :clone https://github.com/comfyanonymous/ComfyUI.git ComfyUI
call :clone https://github.com/AUTOMATIC1111/stable-diffusion-webui.git stable-diffusion-webui
call :clone https://github.com/guoyww/AnimateDiff.git AnimateDiff
call :clone https://github.com/continue-revolution/sd-webui-animatediff.git sd-webui-animatediff

echo.
echo Selesai. Cek folder repos\ untuk hasil clone.
echo Catatan: beberapa repo besar (ComfyUI/A1111) butuh waktu & disk.
pause
exit /b 0

:clone
set URL=%~1
set DIR=%~2
if exist "%DIR%\.git" (
  echo [SKIP] %DIR% sudah ada, update...
  git -C "%DIR%" pull --ff-only
) else (
  echo [CLONE] %URL%
  git clone --depth 1 "%URL%" "%DIR%"
)
if errorlevel 1 (
  echo [WARN] Gagal clone %DIR% (lanjut repo berikutnya)
)
exit /b 0
