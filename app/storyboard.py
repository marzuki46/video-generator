from __future__ import annotations

from dataclasses import dataclass
from typing import List
from .models import Project, Scene


@dataclass
class StoryRequest:
    title: str
    theme: str
    audience: str = "anak-anak"  # anak-anak | umum | remaja
    style: str = "anak"  # anak | film_pendek | umum
    total_minutes: float = 12.0
    tone: str = "ceria, edukatif, positif"
    language: str = "id"


def _chunk_duration(total_sec: int, scene_sec: int) -> List[int]:
    n = max(1, round(total_sec / scene_sec))
    durations = [scene_sec] * n
    diff = total_sec - sum(durations)
    durations[-1] = max(2, durations[-1] + diff)
    return durations


def generate_storyboard(req: StoryRequest) -> Project:
    """Generate a structured storyboard (scenes) from a high-level request.

    This is an offline, deterministic generator (no API key required).
    It produces editable scenes: narration + image prompt + duration.
    """
    total_sec = int(max(0.5, req.total_minutes) * 60)
    is_kids = req.style == "anak" or "anak" in req.audience.lower()

    if is_kids:
        scene_sec = 8
        beats = _kids_beats(req.theme, req.title)
    else:
        scene_sec = 10
        beats = _film_beats(req.theme, req.title)

    durations = _chunk_duration(total_sec, scene_sec)
    # expand beats to match durations
    scenes_plan = []
    i = 0
    while len(scenes_plan) < len(durations):
        beat = beats[i % len(beats)]
        # add variation index for repeated beats
        repeat = i // len(beats)
        label = beat["title"] if repeat == 0 else f"{beat['title']} ({repeat+1})"
        scenes_plan.append({
            "title": label,
            "narration": beat["narration"],
            "prompt": beat["prompt"],
            "section": beat.get("section", "middle"),
        })
        i += 1

    # ensure opening/closing are special
    if scenes_plan:
        scenes_plan[0]["title"] = "Pembuka"
        scenes_plan[0]["narration"] = _opening_narration(req)
        scenes_plan[0]["prompt"] = _opening_prompt(req)
        scenes_plan[-1]["title"] = "Penutup"
        scenes_plan[-1]["narration"] = _closing_narration(req)
        scenes_plan[-1]["prompt"] = _closing_prompt(req)

    p = Project(
        name=req.title or "Video Baru",
        description=f"Storyboard otomatis. Tema: {req.theme}. Audiens: {req.audience}. Tone: {req.tone}.",
        target_duration_min=req.total_minutes,
    )
    p.render.style = req.style
    for idx, (plan, dur) in enumerate(zip(scenes_plan, durations)):
        p.scenes.append(Scene(
            title=plan["title"],
            narration=plan["narration"],
            image_prompt=plan["prompt"],
            duration_sec=float(dur),
        ))
    return p


def _opening_narration(req: StoryRequest) -> str:
    if req.style == "anak":
        return f"Halo teman-teman! Hari ini kita akan belajar dan bernyanyi tentang {req.theme}. Siap? Yuk mulai!"
    return f"Ini adalah cerita tentang {req.theme}. Mari kita ikuti kisahnya dari awal."


def _closing_narration(req: StoryRequest) -> str:
    if req.style == "anak":
        return f"Wah, seru sekali ya belajar tentang {req.theme}! Terima kasih sudah menonton. Sampai jumpa, teman-teman!"
    return f"Demikian cerita tentang {req.theme}. Terima kasih sudah menonton."


def _opening_prompt(req: StoryRequest) -> str:
    if req.style == "anak":
        return f"children's book illustration, opening scene, cheerful kids welcoming viewer, theme {req.theme}, bright colorful, cute cartoon style, high quality"
    return f"cinematic opening scene, establishing shot, theme {req.theme}, soft lighting, detailed illustration"


def _closing_prompt(req: StoryRequest) -> str:
    if req.style == "anak":
        return f"children's book illustration, happy ending, kids waving goodbye, rainbow and stars, theme {req.theme}, colorful, cute"
    return f"cinematic closing scene, hopeful ending, theme {req.theme}, warm light, detailed illustration"


def _kids_beats(theme: str, title: str) -> List[dict]:
    return [
        {"title": "Pengenalan", "section": "intro", "narration": f"Kenalan dulu yuk! Ini cerita seru tentang {theme}.", "prompt": f"cute cartoon characters introducing {theme}, children's book illustration, bright colors"},
        {"title": "Ayo Kenali", "section": "learn", "narration": f"Mari kita kenal lebih dekat tentang {theme}.", "prompt": f"educational children's illustration showing {theme}, simple shapes, colorful, friendly"},
        {"title": "Reff / Ajak Bernyanyi", "section": "chorus", "narration": f"Ayo bernyanyi bersama! La la la, tentang {theme} yang kita suka!", "prompt": f"happy kids singing and dancing, musical notes, theme {theme}, colorful cartoon, joyful"},
        {"title": "Cerita 1", "section": "story", "narration": f"Ada cerita menarik tentang {theme}. Yuk kita lihat!", "prompt": f"children's storybook scene about {theme}, cute characters, bright pastel colors"},
        {"title": "Cerita 2", "section": "story", "narration": f"Wah, lihat apa yang terjadi dengan {theme}!", "prompt": f"cute cartoon scene showing {theme} in action, children's illustration, vibrant colors"},
        {"title": "Belajar Bersama", "section": "learn", "narration": f"Kita bisa belajar banyak hal dari {theme}.", "prompt": f"educational scene for kids about {theme}, friendly teacher character, colorful classroom/outdoor"},
        {"title": "Reff / Gerak", "section": "chorus", "narration": f"Ayo ikut bergerak! Tepuk tangan untuk {theme}!", "prompt": f"kids clapping and moving, energetic, theme {theme}, colorful cartoon illustration"},
        {"title": "Bagian Seru", "section": "fun", "narration": f"Ini bagian paling seru tentang {theme}!", "prompt": f"exciting fun scene for children about {theme}, sparkles, bright colors, cute cartoon"},
        {"title": "Pesan Baik", "section": "moral", "narration": f"Dari {theme}, kita belajar untuk selalu berbuat baik.", "prompt": f"heartwarming children's illustration, moral lesson about {theme}, kind characters, warm colors"},
        {"title": "Reff Penutup", "section": "chorus", "narration": f"Sekali lagi! Mari bernyanyi tentang {theme} bersama-sama!", "prompt": f"kids singing together happily, theme {theme}, musical, rainbow background, cartoon style"},
    ]


def _film_beats(theme: str, title: str) -> List[dict]:
    return [
        {"title": "Establishing", "section": "intro", "narration": f"Di sebuah tempat, kisah tentang {theme} dimulai.", "prompt": f"cinematic establishing shot, theme {theme}, wide angle, atmospheric lighting, detailed illustration"},
        {"title": "Pengenalan Tokoh", "section": "intro", "narration": f"Tokoh utama kita memiliki hubungan dekat dengan {theme}.", "prompt": f"character introduction scene, theme {theme}, cinematic, expressive, storybook illustration"},
        {"title": "Kehidupan Normal", "section": "setup", "narration": f"Hari-hari berjalan seperti biasa, sampai sesuatu terjadi.", "prompt": f"normal daily life scene, theme {theme}, calm atmosphere, cinematic illustration"},
        {"title": "Masalah Muncul", "section": "conflict", "narration": f"Tiba-tiba muncul masalah yang berkaitan dengan {theme}.", "prompt": f"conflict begins, theme {theme}, dramatic lighting, cinematic animated scene"},
        {"title": "Usaha Pertama", "section": "conflict", "narration": f"Mereka mencoba mencari cara untuk mengatasi masalah.", "prompt": f"characters trying to solve problem, theme {theme}, determined expressions, cinematic"},
        {"title": "Komplikasi", "section": "rising", "narration": f"Ternyata masalahnya lebih sulit dari yang dibayangkan.", "prompt": f"complication scene, tension, theme {theme}, dramatic cinematic illustration"},
        {"title": "Klimaks", "section": "climax", "narration": f"Inilah momen paling menegangkan dalam kisah {theme}.", "prompt": f"climactic moment, high tension, theme {theme}, dramatic lighting, cinematic"},
        {"title": "Resolusi", "section": "resolution", "narration": f"Akhirnya, ada jalan keluar untuk masalah ini.", "prompt": f"resolution scene, relief, theme {theme}, warm lighting, cinematic illustration"},
        {"title": "Pesan", "section": "ending", "narration": f"Dari kisah ini kita belajar sesuatu yang berharga tentang {theme}.", "prompt": f"reflective ending scene, theme {theme}, meaningful moment, cinematic, warm colors"},
    ]


def storyboard_to_text(project: Project) -> str:
    """Export storyboard as readable text (for review / copy to LLM)."""
    lines = []
    lines.append(f"# Storyboard: {project.name}")
    lines.append(f"Deskripsi: {project.description}")
    lines.append(f"Target: {project.target_duration_min} menit ({project.total_duration_sec():.0f} detik)")
    lines.append("")
    for i, s in enumerate(project.scenes, 1):
        lines.append(f"## Scene {i}: {s.title} ({s.duration_sec:.0f}s)")
        lines.append(f"NARASI: {s.narration}")
        lines.append(f"PROMPT GAMBAR: {s.image_prompt}")
        lines.append("")
    return "\n".join(lines)
