# Marzuki Video Generator

Aplikasi desktop (Python + Tkinter) untuk produksi video animasi end-to-end:
**Storyboard → Gambar → TTS/Narasi → Render Video MP4**, dengan opsi produksi via **Google Colab (GPU)** memakai akun Google kamu.

Lokasi project: `E:\marzuki\Program Marzuki\Video Generator`

## Yang baru (v1.1)
- **Generate Storyboard otomatis** dari ide/tema + target durasi (mis. 12 menit).
- **Generate Gambar** (placeholder lokal otomatis; bisa diganti gambar AI/manual). Dukungan hook API A1111 lokal (`app/image_gen.py`).
- **Pipeline end-to-end di UI**: `1) Generate Storyboard` → `2) Generate Gambar` → `3) Render Video`.
- **Export storyboard ke TXT** (untuk review / dipakai di tool lain).
- **Build EXE** (PyInstaller) + launcher + shortcut Desktop (tidak perlu cari folder/klik bat manual).
- **Cek/Terapkan Update** (git pull) dari dalam aplikasi.
- Folder `repos/` + `install_repos.bat` untuk mengimpor repo-repo terkait produksi.

## Fitur utama
- Proyek video berbasis *scene* (judul, narasi, prompt gambar, durasi, gambar/audio per scene).
- Template otomatis: Lagu Anak & Film Pendek.
- Render lokal MP4 (FFmpeg + Ken Burns zoom/pan + TTS edge-tts + mix BGM).
- Generate Notebook Google Colab siap pakai (GPU T4) untuk render/generate AI.
- Simpan/muat proyek `.json`.

## Auth Google (AMAN)
Aplikasi **TIDAK** meminta dan **TIDAK** menyimpan password Google.
- Auth Colab dilakukan oleh kamu sendiri lewat browser saat menjalankan sel `drive.mount('/content/drive')` di notebook (akun Google yang sedang login).
- Tombol "Buka Google Colab" hanya membuka browser.
- Email di Pengaturan hanya label lokal (`config.json`).

## Cara instal (sekali saja)
1. Install Python 3.10+ (centang **Add Python to PATH**).
2. Install FFmpeg:
   ```powershell
   winget install Gyan.FFmpeg
   ```
3. Double-click `setup.bat` (membuat `.venv` dan install dependensi).
4. (Opsional) Double-click `install_repos.bat` untuk clone repo produksi ke folder `repos/`.
5. (Opsional) Jalankan `create_shortcut.ps1` untuk membuat shortcut Desktop:
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\create_shortcut.ps1
   ```

## Cara menjalankan (tanpa nyari folder)
- Pakai shortcut Desktop **"Marzuki Video Generator"** (setelah langkah 5), atau
- Double-click `launcher.bat` (akan pakai EXE jika sudah di-build, kalau tidak pakai Python venv).

## Build jadi EXE (opsional)
```bat
build_exe.bat
```
Hasil: `dist\MarzukiVideoGenerator\MarzukiVideoGenerator.exe`
Lalu jalankan `create_shortcut.ps1` agar shortcut mengarah ke launcher (launcher otomatis prioritas EXE).

## Workflow end-to-end (rekomendasi)
### A. Dari ide → video (lokal/draft)
1. Buka app (shortcut/launcher).
2. Klik **"1) Generate Storyboard"** → isi judul, tema, durasi (mis. 12 menit), style.
3. Edit scene (narasi, prompt gambar, durasi). Bisa **Export Storyboard TXT** untuk review.
4. Klik **"2) Generate Gambar"** (placeholder lokal). Ganti dengan gambar AI/manual jika ada.
5. (Opsional) set BGM, voice TTS.
6. Klik **"3) Render Video"** → MP4 di folder `output/`.

### B. Produksi via Google Colab (GPU, akun kamu)
1. Setelah storyboard siap, klik **Generate Notebook Colab**.
2. Klik **Buka Google Colab** (login akun Google kamu).
3. Upload `notebooks/Video_Generator_Colab.ipynb`, set runtime GPU T4.
4. Jalankan sel berurutan (mount Drive = auth akun kamu).
5. Untuk gambar AI: set `USE_AI_IMAGES = True` di sel gambar.
6. Hasil MP4 tersimpan ke `MyDrive/MarzukiVideoGenerator/output/`.

## Membuat video lagu anak 12 menit
- Gunakan **Proyek Baru (Lagu Anak)** atau **Generate Storyboard** dengan durasi `12`.
- Template 12 menit menghasilkan ~90 scene (total 720 detik) yang bisa kamu edit.
- Contoh proyek sudah disediakan: `projects/contoh-lagu-anak-12-menit.json`.

## Repo/paket yang dipakai
### Dependensi Python lokal (`requirements.txt`, di-install oleh `setup.bat`)
- `Pillow` (gambar/slide)
- `edge-tts` (TTS narasi)
- `moviepy`, `imageio-ffmpeg` (util video)
- `requests` (HTTP/API lokal)
- `google-auth`, `google-auth-oauthlib`, `google-api-python-client` (opsional integrasi Drive)

### Repo yang di-clone ke `repos/` (oleh `install_repos.bat`)
- `edge-tts` (referensi TTS)
- `moviepy` (referensi video)
- `pydub` (audio)
- `diffusers` (image generation)
- `whisper` (speech-to-text)
- `AnimateDiff` (animasi)
- (opsional besar, ada di script): `ComfyUI`, `stable-diffusion-webui`, `sd-webui-animatediff`

### Di Google Colab (oleh notebook)
- `edge-tts`, `moviepy`, `pillow`, `tqdm`, `ffmpeg`
- opsional AI image: `diffusers`, `transformers`, `accelerate`, `safetensors`, `torch`, model `stabilityai/sd-turbo`

## Update aplikasi
- Jika folder ini jadi git repo + remote: pakai tombol **Cek Update** / **Terapkan Update (git)** di app.
- Atau jalankan update manual (copy versi baru / git pull).
- Versi app ada di `version.json`.

## Keamanan
- Tidak ada password Google disimpan.
- `config.json`, token, client secret di-ignore (`.gitignore`).
- Jangan jalankan notebook/script dari sumber yang tidak dipercaya.

## Batasan jujur
- Video 12 menit full AI frame-by-frame tidak realistis di Colab gratis; workflow realistis: gambar (AI/manual) + Ken Burns + TTS/BGM.
- Generate gambar AI butuh GPU (Colab/A1111/ComfyUI). Mode lokal default membuat placeholder yang bisa diganti.
- TTS edge-tts butuh internet.
- `build_exe.bat` butuh PyInstaller (akan di-install otomatis saat build).
