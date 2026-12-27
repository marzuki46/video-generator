from __future__ import annotations

import base64
import json
import time
import urllib.parse
from pathlib import Path
from typing import Optional, Callable

import requests

from .models import Project, Scene
from .pipeline import make_placeholder_image


ProgressCB = Optional[Callable[[float, str], None]]


def _report(cb: ProgressCB, pct: float, msg: str):
    if cb:
        cb(pct, msg)


def generate_placeholder_images(project: Project, out_dir: Path, progress_cb: ProgressCB = None) -> int:
    """Generate placeholder slide images for scenes that don't have an image. Returns count generated."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    count = 0
    total = len(project.scenes)
    for i, scene in enumerate(project.scenes):
        if scene.image_path and Path(scene.image_path).exists():
            continue
        out = out_dir / f"scene_{i+1:03d}_{_safe(scene.title)}.png"
        make_placeholder_image(scene, project.render.width, project.render.height, project.render.bg_color, out)
        scene.image_path = str(out)
        count += 1
        _report(progress_cb, (i + 1) / max(1, total) * 100, f"Placeholder gambar {i+1}/{total}: {scene.title}")
    return count


def generate_images_pollinations(
    project: Project,
    out_dir: Path,
    width: int = 1280,
    height: int = 720,
    model: str = "flux",
    progress_cb: ProgressCB = None,
) -> int:
    """Generate real storyboard images via Pollinations (free, no API key, needs internet).

    Sends only the image prompt text to the service. No passwords/tokens.
    Falls back to placeholder per-scene on failure.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    count = 0
    total = len(project.scenes)
    session = requests.Session()
    for i, scene in enumerate(project.scenes):
        if scene.image_path and Path(scene.image_path).exists():
            continue
        prompt = (scene.image_prompt or scene.narration or scene.title or "storyboard scene").strip()
        style = project.render.style
        if style == "anak":
            prompt = prompt + ", children's book illustration, colorful, cute, safe for kids, storyboard"
        else:
            prompt = prompt + ", cinematic storyboard illustration, detailed"
        # keep prompt reasonable
        prompt = prompt[:600]
        encoded = urllib.parse.quote(prompt, safe="")
        url = f"https://image.pollinations.ai/prompt/{encoded}?width={width}&height={height}&nologo=true&seed={i+1}&model={urllib.parse.quote(model)}"
        _report(progress_cb, (i / max(1, total)) * 100, f"Generate gambar AI {i+1}/{total}: {scene.title}")
        out = out_dir / f"scene_{i+1:03d}_{_safe(scene.title)}.png"
        try:
            resp = session.get(url, timeout=120)
            resp.raise_for_status()
            content = resp.content
            # basic sanity check
            if len(content) < 5000:
                raise RuntimeError("Response terlalu kecil, bukan gambar valid")
            out.write_bytes(content)
            scene.image_path = str(out)
            count += 1
        except Exception as e:
            _report(progress_cb, (i / max(1, total)) * 100, f"Gagal AI scene {i+1} ({e}); pakai placeholder.")
            make_placeholder_image(scene, project.render.width, project.render.height, project.render.bg_color, out)
            scene.image_path = str(out)
            count += 1
        # small delay to be polite
        time.sleep(0.5)
    _report(progress_cb, 100, f"Selesai generate gambar ({count} scene).")
    return count


def generate_images_a1111(
    project: Project,
    out_dir: Path,
    api_url: str = "http://127.0.0.1:7860",
    steps: int = 20,
    width: int = 768,
    height: int = 512,
    progress_cb: ProgressCB = None,
) -> int:
    """Generate images via AUTOMATIC1111 Stable Diffusion WebUI API (if running locally).

    API must be started with --api. This is optional; user controls the endpoint.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    count = 0
    total = len(project.scenes)
    for i, scene in enumerate(project.scenes):
        if scene.image_path and Path(scene.image_path).exists():
            continue
        prompt = scene.image_prompt or scene.narration or scene.title
        style = project.render.style
        if style == "anak":
            prompt = prompt + ", children's book illustration, cute, colorful, safe for kids, high quality"
        payload = {
            "prompt": prompt,
            "negative_prompt": "nsfw, nude, violence, gore, blurry, low quality, watermark, text",
            "steps": steps,
            "width": width,
            "height": height,
        }
        _report(progress_cb, (i / max(1, total)) * 100, f"Generate gambar AI {i+1}/{total}: {scene.title}")
        try:
            resp = requests.post(f"{api_url.rstrip('/')}/sdapi/v1/txt2img", json=payload, timeout=300)
            resp.raise_for_status()
            data = resp.json()
            images = data.get("images", [])
            if not images:
                raise RuntimeError("API tidak mengembalikan gambar")
            img_bytes = base64.b64decode(images[0])
            out = out_dir / f"scene_{i+1:03d}_{_safe(scene.title)}.png"
            out.write_bytes(img_bytes)
            scene.image_path = str(out)
            count += 1
        except Exception as e:
            _report(progress_cb, (i / max(1, total)) * 100, f"Gagal gambar scene {i+1} ({e}); pakai placeholder.")
            out = out_dir / f"scene_{i+1:03d}_{_safe(scene.title)}.png"
            make_placeholder_image(scene, project.render.width, project.render.height, project.render.bg_color, out)
            scene.image_path = str(out)
            count += 1
    _report(progress_cb, 100, f"Selesai generate gambar ({count} scene).")
    return count


def _safe(name: str) -> str:
    import re
    s = re.sub(r"[^a-zA-Z0-9_-]+", "-", (name or "").strip()).strip("-").lower()
    return s[:40] or "scene"
