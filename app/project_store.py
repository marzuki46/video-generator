from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import PROJECTS_DIR, OUTPUT_DIR, ASSETS_DIR
from .utils import slugify
from .models import Project

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
VIDEO_EXT = {".mp4", ".mov", ".mkv", ".webm"}


def _name_of(project_or_name: Any) -> str:
    return getattr(project_or_name, "name", None) or str(project_or_name)


def project_dir(project_or_name: Any) -> Path:
    """Folder khusus per proyek: projects/<slug>/"""
    d = PROJECTS_DIR / slugify(_name_of(project_or_name))
    d.mkdir(parents=True, exist_ok=True)
    return d


def project_json_path(project_or_name: Any) -> Path:
    return project_dir(project_or_name) / "project.json"


def project_images_dir(project_or_name: Any) -> Path:
    d = project_dir(project_or_name) / "images"
    d.mkdir(parents=True, exist_ok=True)
    return d


def project_audio_dir(project_or_name: Any) -> Path:
    d = project_dir(project_or_name) / "audio"
    d.mkdir(parents=True, exist_ok=True)
    return d


def project_videos_dir(project_or_name: Any) -> Path:
    d = project_dir(project_or_name) / "video"
    d.mkdir(parents=True, exist_ok=True)
    return d


def save_project(project: Project, path: Optional[Path] = None) -> Path:
    if path is None:
        path = project_json_path(project)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    project.save(path)
    # ensure the standard per-project folders exist
    if path.name == "project.json" and path.parent.parent == PROJECTS_DIR:
        project_images_dir(project)
        project_audio_dir(project)
        project_videos_dir(project)
    return path


def _collect_images(project: Project, json_path: Path) -> List[Path]:
    found: List[Path] = []
    seen = set()

    def add(p: Path):
        try:
            rp = p.resolve()
        except Exception:
            rp = p
        if rp in seen:
            return
        if p.exists() and p.is_file():
            seen.add(rp)
            found.append(p)

    # 1) paths referenced by scenes
    for s in project.scenes:
        if s.image_path:
            add(Path(s.image_path))
    # 2) standard per-project images folder next to project.json
    for cand in (json_path.parent / "images", project_images_dir(project)):
        if cand.exists():
            for f in sorted(cand.iterdir()):
                if f.suffix.lower() in IMAGE_EXT:
                    add(f)
    # 3) legacy assets/images/<slug>
    legacy = ASSETS_DIR / "images" / slugify(project.name)
    if legacy.exists():
        for f in sorted(legacy.iterdir()):
            if f.suffix.lower() in IMAGE_EXT:
                add(f)
    return found


def _collect_videos(project: Project, json_path: Path) -> List[Path]:
    found: List[Path] = []
    seen = set()
    slug = slugify(project.name)

    def add(p: Path):
        try:
            rp = p.resolve()
        except Exception:
            rp = p
        if rp in seen:
            return
        if p.exists() and p.is_file():
            seen.add(rp)
            found.append(p)

    folders = [json_path.parent / "video", project_videos_dir(project)]
    if json_path.name == "project.json":
        folders.append(json_path.parent)
    for folder in folders:
        if folder.exists():
            for f in folder.iterdir():
                if f.suffix.lower() in VIDEO_EXT:
                    add(f)
    if OUTPUT_DIR.exists():
        for f in OUTPUT_DIR.glob(f"{slug}*.mp4"):
            add(f)
    found.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return found


def list_projects() -> List[Dict[str, Any]]:
    """Scan projects folder for all project JSON files (per-project folder or legacy flat files)."""
    items: List[Dict[str, Any]] = []
    if not PROJECTS_DIR.exists():
        return items
    seen_files = set()
    for json_path in PROJECTS_DIR.rglob("*.json"):
        try:
            rp = json_path.resolve()
        except Exception:
            rp = json_path
        if rp in seen_files:
            continue
        seen_files.add(rp)
        try:
            project = Project.load(json_path)
        except Exception:
            continue
        images = _collect_images(project, json_path)
        videos = _collect_videos(project, json_path)
        items.append({
            "name": project.name,
            "path": json_path,
            "slug": slugify(project.name),
            "updated": json_path.stat().st_mtime,
            "scene_count": len(project.scenes),
            "images": images,
            "videos": videos,
            "project": project,
        })
    items.sort(key=lambda x: x["updated"], reverse=True)
    return items
