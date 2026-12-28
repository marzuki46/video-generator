from __future__ import annotations

import os
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Callable, List, Optional

import tkinter as tk
from tkinter import ttk, messagebox

try:
    from PIL import Image, ImageTk
except Exception:  # pragma: no cover
    Image = None
    ImageTk = None

from .project_store import list_projects


def _open_path(path: Path) -> None:
    try:
        if os.name == "nt":
            os.startfile(str(path))  # type: ignore[attr-defined]
        else:
            webbrowser.open(Path(path).as_uri())
    except Exception as e:
        messagebox.showerror("Gagal membuka file", f"{path}\n\n{e}")


class DashboardWindow(tk.Toplevel):
    """Dashboard semua proyek: lihat gambar & video hasil per proyek tanpa buka folder."""

    def __init__(self, parent, on_open_project: Optional[Callable[[Path], None]] = None):
        super().__init__(parent)
        self.title("Dashboard Proyek & Hasil")
        self.geometry("1180x760")
        self.minsize(980, 640)
        self.on_open_project = on_open_project
        self.items: List[dict] = []
        self._selected: Optional[dict] = None
        self._thumbs = []  # keep ImageTk references
        self._build_ui()
        self.refresh()

    # ---------------- UI ----------------
    def _build_ui(self):
        top = ttk.Frame(self, padding=8)
        top.pack(fill=tk.X)
        ttk.Label(top, text="Dashboard Proyek & Hasil", font=("Segoe UI", 13, "bold")).pack(side=tk.LEFT)
        ttk.Button(top, text="Refresh", command=self.refresh).pack(side=tk.RIGHT, padx=4)
        ttk.Button(top, text="Buka Folder Proyek", command=self._open_project_folder).pack(side=tk.RIGHT, padx=4)
        ttk.Button(top, text="Buka di Editor", command=self._open_selected_in_editor).pack(side=tk.RIGHT, padx=4)

        body = ttk.Panedwindow(self, orient=tk.HORIZONTAL)
        body.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))

        # Left: project list
        left = ttk.Frame(body, padding=4)
        body.add(left, weight=1)
        ttk.Label(left, text="Daftar Proyek").pack(anchor=tk.W)
        lf = ttk.Frame(left)
        lf.pack(fill=tk.BOTH, expand=True, pady=4)
        self.project_list = tk.Listbox(lf, exportselection=False, width=42)
        sb = ttk.Scrollbar(lf, orient=tk.VERTICAL, command=self.project_list.yview)
        self.project_list.configure(yscrollcommand=sb.set)
        self.project_list.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.project_list.bind("<<ListboxSelect>>", self._on_select)
        self.project_list.bind("<Double-Button-1>", lambda e: self._open_selected_in_editor())

        # Right: detail + preview
        right = ttk.Frame(body, padding=4)
        body.add(right, weight=3)
        self.info_var = tk.StringVar(value="Pilih proyek di kiri.")
        ttk.Label(right, textvariable=self.info_var, font=("Segoe UI", 10, "bold"), wraplength=720, justify=tk.LEFT).pack(anchor=tk.W, pady=(0, 4))

        # Videos section
        self.video_frame = ttk.LabelFrame(right, text="Video Hasil (MP4)")
        self.video_frame.pack(fill=tk.X, pady=4)

        # Images gallery (scrollable)
        self.gallery_frame = ttk.LabelFrame(right, text="Gambar Storyboard")
        self.gallery_frame.pack(fill=tk.BOTH, expand=True, pady=4)
        self.canvas = tk.Canvas(self.gallery_frame, highlightthickness=0, height=380)
        vsb = ttk.Scrollbar(self.gallery_frame, orient=tk.VERTICAL, command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=vsb.set)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.gallery_inner = ttk.Frame(self.canvas)
        self._win_id = self.canvas.create_window((0, 0), window=self.gallery_inner, anchor=tk.NW)
        self.gallery_inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._win_id, width=e.width))
        self.canvas.bind("<Enter>", lambda e: self.canvas.bind_all("<MouseWheel>", self._on_mousewheel))
        self.canvas.bind("<Leave>", lambda e: self.canvas.unbind_all("<MouseWheel>"))

    def _on_mousewheel(self, event):
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    # ---------------- Data ----------------
    def refresh(self):
        self.items = list_projects()
        self.project_list.delete(0, tk.END)
        for it in self.items:
            dt = datetime.fromtimestamp(it["updated"]).strftime("%d/%m %H:%M")
            self.project_list.insert(
                tk.END,
                f"{it['name']}  •  {it['scene_count']} scene, {len(it['images'])} img, {len(it['videos'])} video  [{dt}]",
            )
        if not self.items:
            self.info_var.set("Belum ada proyek. Buat proyek dulu di tab Editor.")
            self._clear_gallery()
            self._clear_videos()
        else:
            sel = 0
            if self._selected:
                for i, it in enumerate(self.items):
                    if it["path"] == self._selected["path"]:
                        sel = i
                        break
            self.project_list.selection_set(sel)
            self._show_project(self.items[sel])

    def _on_select(self, _event=None):
        sel = self.project_list.curselection()
        if not sel:
            return
        idx = int(sel[0])
        if 0 <= idx < len(self.items):
            self._show_project(self.items[idx])

    def _show_project(self, it: dict):
        self._selected = it
        self.info_var.set(
            f"{it['name']} — {it['scene_count']} scene | {len(it['images'])} gambar | {len(it['videos'])} video\n"
            f"Lokasi: {it['path']}"
        )
        self._show_videos(it["videos"])
        self._show_gallery(it["images"])

    # ---------------- Videos ----------------
    def _clear_videos(self):
        for w in self.video_frame.winfo_children():
            w.destroy()

    def _show_videos(self, videos: List[Path]):
        self._clear_videos()
        if not videos:
            ttk.Label(self.video_frame, text="Belum ada video. Lakukan Render Video dulu.", foreground="#777").pack(anchor=tk.W, padx=6, pady=4)
            return
        for v in videos[:5]:
            row = ttk.Frame(self.video_frame)
            row.pack(fill=tk.X, padx=4, pady=2)
            try:
                mt = datetime.fromtimestamp(v.stat().st_mtime).strftime("%d/%m %H:%M")
                size_mb = v.stat().st_size / (1024 * 1024)
            except Exception:
                mt, size_mb = "-", 0
            ttk.Label(row, text=f"🎬 {v.name}  ({size_mb:.1f} MB, {mt})").pack(side=tk.LEFT)
            ttk.Button(row, text="▶ Putar", command=lambda p=v: self._play_video(p)).pack(side=tk.RIGHT, padx=2)
            ttk.Button(row, text="Buka Folder", command=lambda p=v: _open_path(p.parent)).pack(side=tk.RIGHT, padx=2)

    def _play_video(self, path: Path):
        _open_path(path)

    # ---------------- Gallery ----------------
    def _clear_gallery(self):
        for w in self.gallery_inner.winfo_children():
            w.destroy()
        self._thumbs.clear()

    def _show_gallery(self, images: List[Path]):
        self._clear_gallery()
        if not images:
            ttk.Label(self.gallery_inner, text="Belum ada gambar. Klik 'Generate Gambar Storyboard' di Editor.", foreground="#777").pack(anchor=tk.W, padx=6, pady=6)
            return
        if Image is None or ImageTk is None:
            for p in images:
                ttk.Button(self.gallery_inner, text=p.name, command=lambda pp=p: _open_path(pp)).pack(anchor=tk.W, padx=4, pady=2)
            return

        cols = 4
        max_items = 120
        for idx, p in enumerate(images[:max_items]):
            try:
                im = Image.open(p)
                im = im.convert("RGB")
                im.thumbnail((210, 118))
                photo = ImageTk.PhotoImage(im)
                self._thumbs.append(photo)
                cell = ttk.Frame(self.gallery_inner, padding=3)
                cell.grid(row=idx // cols, column=idx % cols, padx=4, pady=4, sticky="n")
                btn = ttk.Button(cell, image=photo, command=lambda pp=p: self._preview_image(pp))
                btn.image = photo  # type: ignore[attr-defined]
                btn.pack()
                ttk.Label(cell, text=f"{idx+1:02d}. {p.stem[:26]}", font=("Segoe UI", 8)).pack()
            except Exception:
                cell = ttk.Frame(self.gallery_inner, padding=3)
                cell.grid(row=idx // cols, column=idx % cols, padx=4, pady=4, sticky="n")
                ttk.Button(cell, text=caption_or_name(p), command=lambda pp=p: _open_path(pp)).pack()
        if len(images) > max_items:
            ttk.Label(self.gallery_inner, text=f"... dan {len(images)-max_items} gambar lain.", foreground="#777").grid(row=(max_items // cols) + 1, column=0, columnspan=cols, sticky="w", padx=6, pady=6)

    def _preview_image(self, path: Path):
        win = tk.Toplevel(self)
        win.title(path.name)
        win.geometry("1000x650")
        if Image is None or ImageTk is None:
            _open_path(path)
            win.destroy()
            return
        try:
            im = Image.open(path).convert("RGB")
            im.thumbnail((960, 580))
            photo = ImageTk.PhotoImage(im)
            lbl = ttk.Label(win, image=photo)
            lbl.image = photo  # type: ignore[attr-defined]
            lbl.pack(padx=8, pady=8)
            bar = ttk.Frame(win)
            bar.pack(pady=4)
            ttk.Button(bar, text="Buka di Viewer Default", command=lambda: _open_path(path)).pack(side=tk.LEFT, padx=4)
            ttk.Button(bar, text="Tutup", command=win.destroy).pack(side=tk.LEFT, padx=4)
        except Exception as e:
            messagebox.showerror("Gagal preview", f"{path}\n\n{e}", parent=win)
            win.destroy()

    # ---------------- Actions ----------------
    def _open_project_folder(self):
        if self._selected:
            _open_path(self._selected["path"].parent)

    def _open_selected_in_editor(self):
        if not self._selected:
            return
        if self.on_open_project:
            self.on_open_project(self._selected["path"])


def caption_or_name(p: Path) -> str:
    return p.stem[:26]
