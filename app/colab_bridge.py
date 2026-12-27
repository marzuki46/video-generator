from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from .config import NOTEBOOKS_DIR
from .models import Project


def build_colab_notebook(project: Optional[Project] = None) -> dict:
    """Return a Colab-ready notebook dict tailored to the project."""
    project_name = project.name if project else "Proyek Video"
    target_min = project.target_duration_min if project else 12
    style = project.render.style if project else "anak"

    # embed project JSON as default
    project_json = json.dumps(project.to_dict(), ensure_ascii=False, indent=2) if project else "{}"

    cells = []

    def md(src: str):
        cells.append({"cell_type": "markdown", "metadata": {}, "source": src.splitlines(keepends=True)})

    def code(src: str):
        cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": src.splitlines(keepends=True)})

    md(f"""# 🎬 Marzuki Video Generator - Google Colab
Notebook ini dibuat oleh aplikasi desktop **Marzuki Video Generator**.

- **Proyek:** {project_name}
- **Target durasi:** {target_min} menit
- **Style:** {style}

## Cara pakai
1. Pastikan runtime GPU aktif: **Runtime > Change runtime type > T4 GPU**.
2. Jalankan sel **Mount Google Drive** (akan meminta izin ke akun Google kamu).
3. Upload file `project.json` ke folder kerja, atau pakai project JSON yang sudah disematkan di bawah.
4. Jalankan sel berurutan dari atas ke bawah.
5. Hasil video MP4 akan tersimpan di Google Drive: `MyDrive/MarzukiVideoGenerator/output/`.

> **Catatan auth:** Sel mount Drive memakai akun Google yang sedang login di Colab (akun kamu). Aplikasi desktop tidak pernah menyimpan password Google kamu.
""")

    code("""# @title 1) Mount Google Drive (auth ke akun Google kamu)
from google.colab import drive
drive.mount('/content/drive')

import os, json, math, subprocess, shlex
from pathlib import Path

WORK = Path('/content/marzuki_video')
DRIVE_OUT = Path('/content/drive/MyDrive/MarzukiVideoGenerator/output')
WORK.mkdir(parents=True, exist_ok=True)
DRIVE_OUT.mkdir(parents=True, exist_ok=True)
print('Work dir:', WORK)
print('Output Drive:', DRIVE_OUT)
""")

    code("""# @title 2) Install dependencies
# Ini butuh beberapa menit saat pertama kali.
!pip -q install edge-tts moviepy pillow tqdm
# Untuk generasi gambar AI (opsional, butuh GPU). Uncomment jika mau generate gambar AI:
# !pip -q install diffusers transformers accelerate safetensors torch --extra-index-url https://download.pytorch.org/whl/cu121

!apt-get -qq update && apt-get -qq install -y ffmpeg >/dev/null
print('Dependencies ready.')
""")

    code(r"""# @title 3) Load project JSON
# OPSI A: pakai project.json yang di-upload ke /content/marzuki_video/project.json
# OPSI B: pakai JSON yang disematkan dari aplikasi (DEFAULT_PROJECT_JSON di bawah)

DEFAULT_PROJECT_JSON = r'''__PROJECT_JSON_PLACEHOLDER__'''

project_path = WORK / 'project.json'
# Jika user upload project.json manual, itu diprioritaskan
uploaded = WORK / 'project.json'
if uploaded.exists() and uploaded.stat().st_size > 10:
    print('Memakai project.json yang ditemukan di', uploaded)
else:
    project_path.write_text(DEFAULT_PROJECT_JSON, encoding='utf-8')
    print('Memakai project JSON yang disematkan dari aplikasi.')

project = json.loads(project_path.read_text(encoding='utf-8'))
print('Project:', project.get('name'))
print('Scenes:', len(project.get('scenes', [])))
print('Target menit:', project.get('target_duration_min'))
""".replace("__PROJECT_JSON_PLACEHOLDER__", project_json.replace("'''", "\\'\\'\\'")))

    code("""# @title 4) (Opsional) Generate gambar AI per scene dengan Stable Diffusion
# Jalankan sel ini HANYA jika ingin membuat gambar AI otomatis.
# Butuh GPU. Jika tidak, lewati sel ini dan pakai gambar placeholder/gambar manual.

USE_AI_IMAGES = False  # <-- ubah ke True untuk mengaktifkan
MODEL_ID = "stabilityai/sd-turbo"  # cepat, cocok untuk T4. Alternatif: "runwayml/stable-diffusion-v1-5"

if USE_AI_IMAGES:
    import torch
    from diffusers import AutoPipelineForText2Image
    pipe = AutoPipelineForText2Image.from_pretrained(MODEL_ID, torch_dtype=torch.float16, variant="fp16")
    pipe = pipe.to('cuda')
    img_dir = WORK / 'images'
    img_dir.mkdir(exist_ok=True)
    for i, scene in enumerate(project.get('scenes', [])):
        prompt = scene.get('image_prompt') or scene.get('narration') or scene.get('title') or 'colorful illustration'
        # tambahkan style hint
        style = project.get('render',{}).get('style','anak')
        if style == 'anak':
            prompt = prompt + ', children book illustration, cute, colorful, safe for kids'
        out = img_dir / f'scene_{i:03d}.png'
        if out.exists():
            print('skip existing', out.name)
            scene['image_path'] = str(out)
            continue
        print(f'Generating image {i+1}/{len(project["scenes"])}: {prompt[:60]}...')
        image = pipe(prompt=prompt, num_inference_steps=4, guidance_scale=0.0, width=512, height=512).images[0]
        # upscale to target resolution
        W = int(project.get('render',{}).get('width',1280))
        H = int(project.get('render',{}).get('height',720))
        image = image.resize((W,H))
        image.save(out)
        scene['image_path'] = str(out)
    project_path.write_text(json.dumps(project, ensure_ascii=False, indent=2), encoding='utf-8')
    print('AI images done.')
else:
    print('Lewati generasi gambar AI. Placeholder/gambar manual akan dipakai.')
""")

    code("""# @title 5) Generate narasi TTS (edge-tts) untuk setiap scene
import asyncio, edge_tts
from pathlib import Path

audio_dir = WORK / 'audio'
audio_dir.mkdir(exist_ok=True)
voice = project.get('render',{}).get('voice','id-ID-GadisNeural')
rate = project.get('render',{}).get('tts_rate','+0%')

async def make_tts(text, out):
    comm = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    await comm.save(str(out))

for i, scene in enumerate(project.get('scenes', [])):
    text = (scene.get('narration') or '').strip()
    if not text:
        continue
    out = audio_dir / f'scene_{i:03d}.mp3'
    if out.exists() and out.stat().st_size > 0:
        scene['audio_path'] = str(out)
        continue
    print(f'TTS {i+1}/{len(project["scenes"])}: {text[:50]}...')
    try:
        await make_tts(text, out)
        scene['audio_path'] = str(out)
    except Exception as e:
        print('  TTS gagal:', e)

project_path.write_text(json.dumps(project, ensure_ascii=False, indent=2), encoding='utf-8')
print('TTS selesai.')
""")

    code(r"""# @title 6) Render video (FFmpeg + Ken Burns)
from PIL import Image, ImageDraw, ImageFont
import subprocess, math, os, shutil

W = int(project.get('render',{}).get('width',1280))
H = int(project.get('render',{}).get('height',720))
FPS = int(project.get('render',{}).get('fps',30))
BG = project.get('render',{}).get('bg_color','#1a1a2e')

def hex_rgb(v):
    v=v.lstrip('#'); return tuple(int(v[i:i+2],16) for i in (0,2,4)) if len(v)==6 else (26,26,46)

def make_placeholder(scene, out):
    img = Image.new('RGB',(W,H),hex_rgb(BG))
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 42)
        font2 = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 28)
    except:
        font = ImageFont.load_default(); font2 = font
    title = scene.get('title','')
    nar = (scene.get('narration') or '')[:300]
    d.text((60, H//3), title, fill=(255,230,120), font=font)
    y = H//3 + 70
    for line in [nar[i:i+55] for i in range(0,len(nar),55)][:6]:
        d.text((60,y), line, fill=(240,240,240), font=font2); y+=40
    img.save(out)

def run(cmd):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if r.returncode != 0:
        raise RuntimeError('\n'.join(r.stderr.splitlines()[-20:]))
    return r

clips_dir = WORK / 'clips'
clips_dir.mkdir(exist_ok=True)
clips = []

for i, scene in enumerate(project.get('scenes', [])):
    img = scene.get('image_path')
    if not img or not Path(img).exists():
        img = str(clips_dir / f'ph_{i:03d}.png')
        make_placeholder(scene, img)
    audio = scene.get('audio_path')
    dur = float(scene.get('duration_sec', 5))
    # get audio duration
    if audio and Path(audio).exists():
        probe = subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','default=noprint_wrappers=1:nokey=1', audio], capture_output=True, text=True)
        try:
            ad = float(probe.stdout.strip())
            if ad > 0: dur = max(dur, ad + 0.3)
        except: pass
    else:
        audio = None
    out = str(clips_dir / f'clip_{i:03d}.mp4')
    frames = max(1, int(math.ceil(dur*FPS)))
    vf = f"scale={W*2}:{H*2},zoompan=z='min(zoom+0.0008,1.08)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps={FPS},format=yuv420p"
    cmd = ['ffmpeg','-y','-loop','1','-i', img]
    if audio:
        cmd += ['-i', audio]
    else:
        cmd += ['-f','lavfi','-i','anullsrc=channel_layout=stereo:sample_rate=44100']
    cmd += ['-vf', vf, '-t', f'{dur:.3f}', '-c:v','libx264','-preset','veryfast','-crf','23','-c:a','aac','-b:a','192k','-shortest','-movflags','+faststart', out]
    print(f'Render scene {i+1}/{len(project["scenes"])} ({dur:.1f}s)')
    run(cmd)
    clips.append(out)

# concat
listf = WORK / 'concat.txt'
listf.write_text('\n'.join([f"file '{c}'" for c in clips]), encoding='utf-8')
merged = str(WORK / 'merged.mp4')
run(['ffmpeg','-y','-f','concat','-safe','0','-i',str(listf),'-c','copy', merged])

# optional bgm mix
bgm = project.get('bgm_path')
final = str(WORK / 'final.mp4')
if bgm and Path(bgm).exists():
    vol = float(project.get('render',{}).get('bgm_volume',0.15))
    nvol = float(project.get('render',{}).get('narration_volume',1.0))
    flt = f"[1:a]volume={vol},aloop=loop=-1:size=2e+09[bgm];[0:a]volume={nvol}[nar];[nar][bgm]amix=inputs=2:duration=first:dropout_transition=2[a]"
    run(['ffmpeg','-y','-i',merged,'-stream_loop','-1','-i',bgm,'-filter_complex',flt,'-map','0:v','-map','[a]','-c:v','copy','-c:a','aac','-b:a','192k','-shortest','-movflags','+faststart', final])
else:
    shutil.copy2(merged, final)

# copy to Drive
safe_name = ''.join(c for c in project.get('name','video') if c.isalnum() or c in ' -_').strip() or 'video'
dest = DRIVE_OUT / f"{safe_name}.mp4"
shutil.copy2(final, dest)
print('SELESAI!')
print('File lokal:', final)
print('File Drive :', dest)
""")

    code("""# @title 7) Preview / Download
from google.colab import files
# Uncomment untuk download langsung ke komputer:
# files.download(str(WORK / 'final.mp4'))
print('Video ada di Google Drive:', DRIVE_OUT)
print('Atau download manual dari panel file Colab: /content/marzuki_video/final.mp4')
""")

    return {
        "nbformat": 4,
        "nbformat_minor": 0,
        "metadata": {
            "colab": {"provenance": [], "gpuType": "T4"},
            "kernelspec": {"name": "python3", "display_name": "Python 3"},
            "language_info": {"name": "python"},
            "accelerator": "GPU",
        },
        "cells": cells,
    }


def save_colab_notebook(project: Optional[Project] = None, dest: Optional[Path] = None) -> Path:
    nb = build_colab_notebook(project)
    if dest is None:
        dest = NOTEBOOKS_DIR / "Video_Generator_Colab.ipynb"
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(nb, ensure_ascii=False, indent=2), encoding="utf-8")
    return dest
