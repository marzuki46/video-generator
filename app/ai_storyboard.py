from __future__ import annotations

import json
from typing import Any, Dict, List

import requests

from .models import Project, Scene


def build_chatgpt_storyboard_prompt(title: str, theme: str, style: str, total_minutes: float, audience: str, extra: str = "") -> str:
    total_sec = int(max(1, total_minutes) * 60)
    scene_sec = 8 if style == "anak" else 10
    scene_count = max(6, round(total_sec / scene_sec))
    return f"""Kamu adalah penulis storyboard video profesional.

Buat storyboard video dalam Bahasa Indonesia dengan detail berikut:
- Judul: {title}
- Tema/topik: {theme}
- Style: {style} (anak = lagu/animasi anak ceria edukatif; film_pendek = sinematik)
- Audiens: {audience}
- Durasi target: {total_minutes} menit ({total_sec} detik)
- Perkiraan jumlah scene: {scene_count} scene (tiap scene sekitar {scene_sec} detik)
- Catatan tambahan: {extra or '-'}

ATURAN PENTING:
- Kembalikan HANYA JSON valid (tanpa markdown, tanpa penjelasan).
- Struktur JSON:
{{
  "name": "...",
  "description": "...",
  "target_duration_min": {total_minutes},
  "style": "{style}",
  "scenes": [
    {{
      "title": "...",
      "narration": "teks narasi/lirik yang dibacakan (Bahasa Indonesia)",
      "image_prompt": "deskripsi gambar detail untuk generator gambar AI, visual jelas, aman untuk anak jika style anak",
      "duration_sec": {scene_sec}
    }}
  ]
}}

- Total durasi semua scene harus mendekati {total_sec} detik.
- Untuk style anak: nada ceria, edukatif, positif, aman untuk anak.
- Untuk film_pendek: ada pembukaan, konflik, klimaks, resolusi, penutup.
- image_prompt harus spesifik (subjek, aksi, suasana, warna, gaya ilustrasi).
- narration jangan kosong.
"""


def parse_storyboard_json(text: str) -> Project:
    """Parse AI response into Project. Accepts raw JSON or JSON inside text."""
    raw = (text or "").strip()
    # try to extract JSON object
    if not raw.startswith("{"):
        start = raw.find("{")
        end = raw.rfind("}")
        if start >= 0 and end > start:
            raw = raw[start:end+1]
    data = json.loads(raw)
    scenes_data = data.get("scenes") or []
    if not isinstance(scenes_data, list) or not scenes_data:
        raise ValueError("JSON storyboard tidak punya 'scenes'.")

    p = Project(
        name=str(data.get("name") or "Storyboard AI"),
        description=str(data.get("description") or ""),
        target_duration_min=float(data.get("target_duration_min") or 1),
    )
    style = str(data.get("style") or "anak")
    p.render.style = style
    for i, s in enumerate(scenes_data, 1):
        if not isinstance(s, dict):
            continue
        p.scenes.append(Scene(
            title=str(s.get("title") or f"Scene {i}"),
            narration=str(s.get("narration") or ""),
            image_prompt=str(s.get("image_prompt") or s.get("prompt") or ""),
            duration_sec=float(s.get("duration_sec") or s.get("duration") or 8),
        ))
    if not p.scenes:
        raise ValueError("Tidak ada scene valid di JSON.")
    # normalize total duration to target
    target_sec = p.target_duration_min * 60
    total = p.total_duration_sec()
    if total > 0 and abs(total - target_sec) > 5:
        scale = target_sec / total
        for s in p.scenes:
            s.duration_sec = max(2.0, round(s.duration_sec * scale, 2))
        # fix rounding drift
        drift = target_sec - p.total_duration_sec()
        p.scenes[-1].duration_sec = max(2.0, p.scenes[-1].duration_sec + drift)
    return p


def generate_storyboard_via_openai_compatible(
    *,
    base_url: str,
    api_key: str,
    model: str,
    title: str,
    theme: str,
    style: str,
    total_minutes: float,
    audience: str,
    extra: str = "",
    timeout: int = 120,
) -> Project:
    """Call an OpenAI-compatible chat completions API. User supplies their own key."""
    prompt = build_chatgpt_storyboard_prompt(title, theme, style, total_minutes, audience, extra)
    url = base_url.rstrip("/") + "/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "Kamu menghasilkan storyboard video dalam format JSON valid saja."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.7,
    }
    resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
    if resp.status_code >= 400:
        raise RuntimeError(f"API error {resp.status_code}: {resp.text[:500]}")
    data = resp.json()
    content = data["choices"][0]["message"]["content"]
    return parse_storyboard_json(content)
