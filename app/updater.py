from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Tuple

from .config import ROOT_DIR


VERSION_PATH = ROOT_DIR / "version.json"


def read_local_version() -> dict:
    if VERSION_PATH.exists():
        try:
            return json.loads(VERSION_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"name": "Marzuki Video Generator", "version": "0.0.0"}


def get_local_version_str() -> str:
    return str(read_local_version().get("version", "0.0.0"))


def check_git_update() -> Tuple[bool, str]:
    """If this folder is a git repo with a remote, check for updates. Returns (update_available, message)."""
    git_dir = ROOT_DIR / ".git"
    if not git_dir.exists():
        return False, "Folder ini bukan git repo. Update manual: salin file versi baru ke folder ini, atau gunakan repo Git."
    try:
        # fetch
        r = subprocess.run(["git", "fetch"], cwd=str(ROOT_DIR), capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            return False, f"Gagal git fetch: {(r.stderr or r.stdout).strip()[:400]}"
        # compare
        r2 = subprocess.run(["git", "status", "-uno"], cwd=str(ROOT_DIR), capture_output=True, text=True, timeout=30)
        out = (r2.stdout or "") + (r2.stderr or "")
        if "behind" in out.lower():
            return True, "Ada update di remote Git. Klik 'Terapkan Update (git pull)' untuk memperbarui."
        return False, "Aplikasi sudah up-to-date (berdasarkan git)."
    except FileNotFoundError:
        return False, "Git tidak ditemukan di sistem."
    except Exception as e:
        return False, f"Gagal cek update: {e}"


def apply_git_update() -> Tuple[bool, str]:
    git_dir = ROOT_DIR / ".git"
    if not git_dir.exists():
        return False, "Bukan git repo. Tidak bisa auto-update via git."
    try:
        r = subprocess.run(["git", "pull", "--ff-only"], cwd=str(ROOT_DIR), capture_output=True, text=True, timeout=120)
        msg = ((r.stdout or "") + "\n" + (r.stderr or "")).strip()
        if r.returncode != 0:
            return False, f"Update gagal:\n{msg[:800]}"
        return True, f"Update berhasil:\n{msg[:800]}"
    except Exception as e:
        return False, f"Update gagal: {e}"
