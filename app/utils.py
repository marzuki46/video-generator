from __future__ import annotations

import re
from pathlib import Path
from typing import List

from .models import Project, Scene


def slugify(name: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9\- _]", "", name).strip().lower()
    s = re.sub(r"[\s_]+", "-", s)
    return s[:60] or "project"


def ensure_unique_path(path: Path) -> Path:
    if not path.exists():
        return path
    stem = path.stem
    suf = path.suffix
    parent = path.parent
    i = 2
    while True:
        cand = parent / f"{stem}-{i}{suf}"
        if not cand.exists():
            return cand
        i += 1


def build_kids_song_project(title: str, theme: str, total_minutes: float = 12.0) -> Project:
    """Generate a scaffold project for a children's song animation with the target duration.

    This creates scene placeholders (each ~8 seconds) that the user can edit.
    For a 12-minute video that means ~90 scenes; we group into sections to keep it manageable.
    """
    total_minutes = max(0.5, float(total_minutes))
    total_sec = int(total_minutes * 60)
    scene_dur = 8  # seconds per scene
    scene_count = max(6, round(total_sec / scene_dur))

    p = Project(
        name=title or "Lagu Anak",
        description=f"Animasi lagu anak-anak bertema: {theme}",
        target_duration_min=total_minutes,
    )
    p.render.style = "anak"
    p.render.subtitle_enabled = True

    # Structure: opening, verses/chorus repeated, closing
    sections: List[tuple[str, str]] = []
    sections.append(("Pembuka", f"Halo teman-teman! Mari kita bernyanyi tentang {theme}."))
    # middle sections
    middle = scene_count - 2
    verse_num = 1
    for i in range(middle):
        if i % 8 == 0:
            sections.append((f"Reff { (i//8)+1 }", f"Ayo bersama, bernyanyi tentang {theme}! Lalala, senang sekali!"))
        else:
            sections.append((f"Bait {verse_num}", f"Cerita tentang {theme} yang indah dan menyenangkan untuk kita semua."))
            verse_num += 1
    sections.append(("Penutup", f"Terima kasih teman-teman! Sampai jumpa di lagu {theme} berikutnya."))

    # trim/extend to exact scene_count
    sections = sections[:scene_count]
    while len(sections) < scene_count:
        sections.append((f"Scene {len(sections)+1}", f"Lanjutan cerita tentang {theme}."))

    for i, (sec_title, narration) in enumerate(sections):
        prompt = _kids_prompt(theme, sec_title, i)
        p.scenes.append(Scene(
            title=sec_title,
            narration=narration,
            image_prompt=prompt,
            duration_sec=scene_dur,
        ))
    # adjust last scene to hit target exactly
    diff = total_sec - p.total_duration_sec()
    if p.scenes and diff != 0:
        p.scenes[-1].duration_sec = max(2.0, p.scenes[-1].duration_sec + diff)

    return p


def build_short_film_project(title: str, theme: str, total_minutes: float = 5.0) -> Project:
    total_minutes = max(0.5, float(total_minutes))
    total_sec = int(total_minutes * 60)
    scene_dur = 10
    scene_count = max(6, round(total_sec / scene_dur))

    p = Project(
        name=title or "Film Pendek",
        description=f"Film pendek animasi bertema: {theme}",
        target_duration_min=total_minutes,
    )
    p.render.style = "film_pendek"

    structure = [
        "Pembukaan / establishing",
        "Pengenalan tokoh",
        "Masalah muncul",
        "Konflik meningkat",
        "Klimaks",
        "Resolusi",
        "Penutup / pesan moral",
    ]
    # expand structure to scene_count
    scenes_plan: List[str] = []
    while len(scenes_plan) < scene_count:
        for s in structure:
            scenes_plan.append(s)
            if len(scenes_plan) >= scene_count:
                break
    scenes_plan = scenes_plan[:scene_count]

    for i, beat in enumerate(scenes_plan):
        p.scenes.append(Scene(
            title=f"{i+1}. {beat}",
            narration=f"[Narasi untuk bagian {beat.lower()} tentang {theme}.]",
            image_prompt=f"cinematic animated scene, {beat}, theme {theme}, soft lighting, detailed illustration, storybook style",
            duration_sec=scene_dur,
        ))
    diff = total_sec - p.total_duration_sec()
    if p.scenes and diff != 0:
        p.scenes[-1].duration_sec = max(2.0, p.scenes[-1].duration_sec + diff)
    return p


def _kids_prompt(theme: str, section: str, idx: int) -> str:
    palettes = [
        "bright pastel colors, sunny",
        "colorful rainbow background, cheerful",
        "soft blue sky, fluffy clouds, cute",
        "warm sunset colors, friendly",
        "magical starry night, gentle glow",
    ]
    pal = palettes[idx % len(palettes)]
    return (
        f"children's book illustration, cute cartoon style, theme {theme}, {section}, "
        f"{pal}, friendly characters, high quality, simple shapes, safe for kids"
    )
