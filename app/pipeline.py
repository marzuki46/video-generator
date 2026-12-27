from __future__ import annotations

import math
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Callable, List, Optional

from PIL import Image, ImageDraw, ImageFont

from .models import Project, Scene
from .tts import generate_tts

ProgressCB = Optional[Callable[[float, str], None]]


def _report(cb: ProgressCB, pct: float, msg: str) -> None:
    if cb:
        cb(max(0.0, min(100.0, pct)), msg)


def _which_ffmpeg(ffmpeg_path: str = "ffmpeg") -> str:
    # If explicit path exists, use it
    p = Path(ffmpeg_path)
    if p.exists():
        return str(p)
    found = shutil.which(ffmpeg_path)
    if found:
        return found
    # common Windows locations
    for cand in [
        r"C:\ffmpeg\bin\ffmpeg.exe",
        r"C:\Program Files\ffmpeg\bin\ffmpeg.exe",
        r"C:\ProgramData\chocolatey\bin\ffmpeg.exe",
    ]:
        if Path(cand).exists():
            return cand
    raise RuntimeError(
        "FFmpeg tidak ditemukan. Pasang FFmpeg dan pastikan ada di PATH, "
        "atau set lokasi ffmpeg di Pengaturan.\n"
        "Contoh install: winget install Gyan.FFmpeg  (atau download dari https://ffmpeg.org/download.html)"
    )


def _run(cmd: List[str], label: str = "ffmpeg") -> None:
    # Hide window on Windows
    creationflags = 0
    startupinfo = None
    if os.name == "nt":
        creationflags = subprocess.CREATE_NO_WINDOW
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    proc = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        creationflags=creationflags,
        startupinfo=startupinfo,
    )
    if proc.returncode != 0:
        err = (proc.stderr or "").strip()
        # keep tail to be readable
        tail = "\n".join(err.splitlines()[-25:])
        raise RuntimeError(f"{label} gagal (exit {proc.returncode}):\n{tail}")


def _safe_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\calibri.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for c in candidates:
        if Path(c).exists():
            try:
                return ImageFont.truetype(c, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> List[str]:
    words = (text or "").split()
    if not words:
        return []
    lines: List[str] = []
    cur = words[0]
    for w in words[1:]:
        test = cur + " " + w
        bbox = draw.textbbox((0, 0), test, font=font)
        if bbox[2] - bbox[0] <= max_width:
            cur = test
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def make_placeholder_image(scene: Scene, width: int, height: int, bg_color: str, out_path: Path) -> Path:
    """Create a simple slide image with title + narration text."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    # gradient-like background
    base = Image.new("RGB", (width, height), bg_color)
    draw = ImageDraw.Draw(base)
    # simple decorative gradient
    top = _hex_to_rgb(bg_color)
    accent = _blend(top, (255, 200, 80), 0.25)
    for y in range(height):
        t = y / max(1, height - 1)
        c = _blend(top, accent, t * 0.6)
        draw.line([(0, y), (width, y)], fill=c)

    # decorative circles
    for cx, cy, r, alpha_col in [(width - 120, 120, 180, (255, 255, 255)), (120, height - 100, 140, (255, 255, 255))]:
        overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        od = ImageDraw.Draw(overlay)
        od.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(*alpha_col, 25))
        base = Image.alpha_composite(base.convert("RGBA"), overlay).convert("RGB")
        draw = ImageDraw.Draw(base)

    title_font = _safe_font(max(28, width // 22))
    body_font = _safe_font(max(20, width // 36))
    margin = width // 12
    max_w = width - margin * 2

    y = height // 5
    title = (scene.title or "").strip()
    if title:
        lines = _wrap_text(draw, title, title_font, max_w)
        for line in lines[:3]:
            bbox = draw.textbbox((0, 0), line, font=title_font)
            tw = bbox[2] - bbox[0]
            draw.text(((width - tw) / 2, y), line, font=title_font, fill=(255, 230, 120))
            y += (bbox[3] - bbox[1]) + 10
        y += 20

    narration = (scene.narration or scene.image_prompt or "").strip()
    if narration:
        lines = _wrap_text(draw, narration, body_font, max_w)
        for line in lines[:8]:
            bbox = draw.textbbox((0, 0), line, font=body_font)
            tw = bbox[2] - bbox[0]
            draw.text(((width - tw) / 2, y), line, font=body_font, fill=(245, 245, 245))
            y += (bbox[3] - bbox[1]) + 8
            if y > height - margin:
                break

    # footer
    footer_font = _safe_font(max(14, width // 60))
    footer = "Marzuki Video Generator"
    bbox = draw.textbbox((0, 0), footer, font=footer_font)
    tw = bbox[2] - bbox[0]
    draw.text(((width - tw) / 2, height - margin // 2), footer, font=footer_font, fill=(220, 220, 220))

    base.save(out_path, format="PNG")
    return out_path


def _hex_to_rgb(value: str) -> tuple:
    v = value.lstrip("#")
    if len(v) == 6:
        return tuple(int(v[i:i+2], 16) for i in (0, 2, 4))
    return (26, 26, 46)


def _blend(a: tuple, b: tuple, t: float) -> tuple:
    t = max(0.0, min(1.0, t))
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _ensure_scene_image(scene: Scene, project: Project, tmp_dir: Path, idx: int) -> Path:
    if scene.image_path:
        p = Path(scene.image_path)
        if p.exists():
            return p
    out = tmp_dir / f"scene_{idx:03d}_img.png"
    return make_placeholder_image(
        scene,
        project.render.width,
        project.render.height,
        project.render.bg_color,
        out,
    )


def _ensure_scene_audio(scene: Scene, project: Project, tmp_dir: Path, idx: int) -> Optional[Path]:
    # explicit audio wins
    if scene.audio_path:
        p = Path(scene.audio_path)
        if p.exists():
            return p
    text = (scene.narration or "").strip()
    if not text:
        return None
    out = tmp_dir / f"scene_{idx:03d}_tts.mp3"
    generate_tts(text, out, voice=project.render.voice, rate=project.render.tts_rate)
    return out


def _audio_duration_seconds(ffprobe: str, audio_path: Path) -> float:
    cmd = [
        ffprobe, "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(audio_path),
    ]
    creationflags = 0
    startupinfo = None
    if os.name == "nt":
        creationflags = subprocess.CREATE_NO_WINDOW
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                          creationflags=creationflags, startupinfo=startupinfo)
    if proc.returncode != 0:
        return 0.0
    try:
        return float((proc.stdout or "0").strip())
    except Exception:
        return 0.0


def _build_scene_clip(
    ffmpeg: str,
    ffprobe: str,
    scene: Scene,
    image: Path,
    audio: Optional[Path],
    idx: int,
    project: Project,
    tmp_dir: Path,
) -> Path:
    width = project.render.width
    height = project.render.height
    fps = project.render.fps
    duration = max(1.0, float(scene.duration_sec))

    # if audio is longer, extend duration to fit audio + small padding
    if audio and audio.exists():
        adur = _audio_duration_seconds(ffprobe, audio)
        if adur > 0:
            duration = max(duration, adur + 0.3)

    out = tmp_dir / f"scene_{idx:03d}_clip.mp4"

    # Ken Burns: slow zoom in
    if scene.ken_burns:
        # zoompan: z goes from 1.0 to 1.08 over duration*fps frames
        frames = max(1, int(math.ceil(duration * fps)))
        z_expr = f"min(zoom+0.0008,1.08)"
        # center pan
        vf = (
            f"scale={width*2}:{height*2},"
            f"zoompan=z='{z_expr}':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={width}x{height}:fps={fps},"
            f"format=yuv420p"
        )
    else:
        vf = f"scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,format=yuv420p"

    cmd = [ffmpeg, "-y", "-loop", "1", "-i", str(image)]
    if audio and audio.exists():
        cmd += ["-i", str(audio)]
        # pad/trim audio to scene duration
        cmd += [
            "-vf", vf,
            "-t", f"{duration:.3f}",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "23",
            "-c:a", "aac",
            "-b:a", "192k",
            "-shortest",
            "-movflags", "+faststart",
            str(out),
        ]
    else:
        # silent audio
        cmd += [
            "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
            "-vf", vf,
            "-t", f"{duration:.3f}",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "23",
            "-c:a", "aac",
            "-b:a", "192k",
            "-shortest",
            "-movflags", "+faststart",
            str(out),
        ]

    _run(cmd, label=f"Render scene {idx+1}")
    return out


def _concat_clips(ffmpeg: str, clips: List[Path], out_path: Path, tmp_dir: Path) -> Path:
    list_file = tmp_dir / "concat_list.txt"
    lines = []
    for c in clips:
        # ffmpeg concat demuxer needs escaped single quotes
        p = str(c.resolve()).replace("'", "'\\''")
        lines.append(f"file '{p}'")
    list_file.write_text("\n".join(lines), encoding="utf-8")
    cmd = [
        ffmpeg, "-y",
        "-f", "concat", "-safe", "0",
        "-i", str(list_file),
        "-c", "copy",
        str(out_path),
    ]
    _run(cmd, label="Gabung scene")
    return out_path


def _mix_bgm(ffmpeg: str, video_path: Path, bgm_path: Path, out_path: Path, bgm_volume: float, narration_volume: float) -> Path:
    # Mix bgm under existing audio; loop bgm; trim to video length
    # [1:a]volume=bgm[bgm];[0:a]volume=nar[nar];[nar][bgm]amix=inputs=2:duration=first:dropout_transition=2[a]
    filter_complex = (
        f"[1:a]volume={bgm_volume},aloop=loop=-1:size=2e+09[bgm];"
        f"[0:a]volume={narration_volume}[nar];"
        f"[nar][bgm]amix=inputs=2:duration=first:dropout_transition=2[a]"
    )
    cmd = [
        ffmpeg, "-y",
        "-i", str(video_path),
        "-stream_loop", "-1", "-i", str(bgm_path),
        "-filter_complex", filter_complex,
        "-map", "0:v", "-map", "[a]",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        "-movflags", "+faststart",
        str(out_path),
    ]
    _run(cmd, label="Mix BGM")
    return out_path


def render_project(
    project: Project,
    output_path: Path,
    ffmpeg_path: str = "ffmpeg",
    progress_cb: ProgressCB = None,
) -> Path:
    """Render a Project to an MP4 file. Returns output_path."""
    if not project.scenes:
        raise ValueError("Proyek belum punya scene. Tambahkan minimal 1 scene.")

    ffmpeg = _which_ffmpeg(ffmpeg_path)
    # ffprobe is usually next to ffmpeg
    ffprobe = shutil.which("ffprobe") or str(Path(ffmpeg).with_name("ffprobe.exe" if os.name == "nt" else "ffprobe"))
    if not Path(ffprobe).exists():
        # fallback: try same dir
        cand = Path(ffmpeg).parent / ("ffprobe.exe" if os.name == "nt" else "ffprobe")
        if cand.exists():
            ffprobe = str(cand)
        else:
            ffprobe = ffmpeg  # will fail duration probe gracefully (returns 0)

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="mvgen_") as td:
        tmp_dir = Path(td)
        clips: List[Path] = []
        total = len(project.scenes)

        for i, scene in enumerate(project.scenes):
            _report(progress_cb, (i / total) * 80, f"Menyiapkan scene {i+1}/{total}: {scene.title}")
            image = _ensure_scene_image(scene, project, tmp_dir, i)
            audio = None
            try:
                audio = _ensure_scene_audio(scene, project, tmp_dir, i)
            except Exception as e:
                # don't fail whole render because of TTS; continue silent
                _report(progress_cb, (i / total) * 80, f"Peringatan scene {i+1}: TTS gagal ({e}). Lanjut tanpa narasi.")
                audio = None

            _report(progress_cb, (i / total) * 80 + 2, f"Render scene {i+1}/{total}...")
            clip = _build_scene_clip(ffmpeg, ffprobe, scene, image, audio, i, project, tmp_dir)
            clips.append(clip)

        _report(progress_cb, 85, "Menggabungkan semua scene...")
        merged = tmp_dir / "merged.mp4"
        _concat_clips(ffmpeg, clips, merged, tmp_dir)

        final_source = merged
        bgm = Path(project.bgm_path) if project.bgm_path else None
        if bgm and bgm.exists():
            _report(progress_cb, 92, "Mencampur musik latar (BGM)...")
            mixed = tmp_dir / "mixed.mp4"
            _mix_bgm(ffmpeg, merged, bgm, mixed, project.render.bgm_volume, project.render.narration_volume)
            final_source = mixed

        _report(progress_cb, 97, "Menyimpan file akhir...")
        shutil.copy2(str(final_source), str(output_path))

    _report(progress_cb, 100, f"Selesai: {output_path}")
    return output_path
