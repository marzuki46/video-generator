from __future__ import annotations

import json
import os
import queue
import subprocess
import threading
import webbrowser
from pathlib import Path
from tkinter import (
    Tk, Frame, Label, Entry, Text, Button, Listbox, Scrollbar, StringVar, DoubleVar,
    IntVar, BooleanVar, END, SINGLE, W, E, N, S, X, Y, BOTH, LEFT, RIGHT, TOP, BOTTOM,
    filedialog, messagebox, simpledialog, ttk,
)

from .config import (
    APP_NAME, APP_VERSION, PROJECTS_DIR, OUTPUT_DIR, NOTEBOOKS_DIR, ROOT_DIR, ASSETS_DIR, AppSettings,
)
from .models import Project, Scene, RenderSettings
from .pipeline import render_project
from .utils import slugify, ensure_unique_path, build_kids_song_project, build_short_film_project
from .colab_bridge import save_colab_notebook
from .tts import RECOMMENDED_VOICES
from .storyboard import StoryRequest, generate_storyboard, storyboard_to_text
from .image_gen import generate_placeholder_images, generate_images_pollinations
from .updater import get_local_version_str, check_git_update, apply_git_update
from .ai_storyboard import build_chatgpt_storyboard_prompt, parse_storyboard_json, generate_storyboard_via_openai_compatible
from . import project_store
from .dashboard import DashboardWindow


class AppUI:
    def __init__(self, root: Tk):
        self.root = root
        self.root.title(f"{APP_NAME} v{APP_VERSION}")
        self.root.geometry("1280x780")
        self.root.minsize(1100, 680)

        self.settings = AppSettings.load()
        self.project: Project = Project.new_sample()
        self.current_project_path: Path | None = None
        self.selected_scene_index: int | None = None
        self._progress_queue: queue.Queue = queue.Queue()
        self._rendering = False

        self._build_ui()
        self._load_project_into_ui()
        self._poll_progress()

    # ---------------- UI BUILD ----------------
    def _build_ui(self):
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(2, weight=1)

        # Header
        header = Frame(self.root, padx=10, pady=6)
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(1, weight=1)
        Label(header, text=f"{APP_NAME}", font=("Segoe UI", 14, "bold")).grid(row=0, column=0, sticky="w")
        Label(header, text="Workflow: Storyboard → Gambar → Audio/TTS → Render Video", fg="#555").grid(row=0, column=1, sticky="w", padx=12)
        self.account_label_var = StringVar(value=self._account_label())
        Label(header, textvariable=self.account_label_var, fg="#2a6").grid(row=0, column=2, sticky="e")

        # Menu/workflow bar (grouped)
        top = Frame(self.root, padx=8, pady=2)
        top.grid(row=1, column=0, sticky="ew")
        for i in range(6):
            top.columnconfigure(i, weight=1)

        # 1. Project
        box_project = ttk.LabelFrame(top, text="1. Proyek")
        box_project.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)
        Button(box_project, text="📊 Dashboard Proyek & Hasil", command=self.open_dashboard, bg="#e8f4ff", width=22).pack(fill=X, padx=6, pady=2)
        Button(box_project, text="Baru: Lagu Anak", command=self.new_kids_project, width=18).pack(fill=X, padx=6, pady=2)
        Button(box_project, text="Baru: Film Pendek", command=self.new_film_project, width=18).pack(fill=X, padx=6, pady=2)
        Button(box_project, text="Buka Proyek", command=self.open_project).pack(fill=X, padx=6, pady=2)
        Button(box_project, text="Simpan", command=self.save_project).pack(fill=X, padx=6, pady=2)
        Button(box_project, text="Simpan Sebagai", command=self.save_project_as).pack(fill=X, padx=6, pady=2)

        # 2. Storyboard
        box_story = ttk.LabelFrame(top, text="2. Storyboard (AI)")
        box_story.grid(row=0, column=1, sticky="nsew", padx=4, pady=4)
        Button(box_story, text="Generate Storyboard (Template)", command=self.generate_storyboard_ui, bg="#eef7ff").pack(fill=X, padx=6, pady=2)
        Button(box_story, text="⭐ Buat Storyboard dengan AI (Default)", command=self.ai_storyboard_default, bg="#ffeec2").pack(fill=X, padx=6, pady=2)
        Button(box_story, text="AI: Gemini (Web) - akun Google", command=self.ai_storyboard_gemini_browser).pack(fill=X, padx=6, pady=2)
        Button(box_story, text="AI: ChatGPT (Web/Codex) - akun kamu", command=self.ai_storyboard_chatgpt_browser).pack(fill=X, padx=6, pady=2)
        Button(box_story, text="Import JSON hasil AI (paste)", command=self.import_storyboard_json_ui, bg="#e8fff0").pack(fill=X, padx=6, pady=2)
        Button(box_story, text="Export Storyboard TXT", command=self.export_storyboard_txt).pack(fill=X, padx=6, pady=2)
        Label(box_story, text="Tanpa API key. Login sekali di browser, tersimpan lokal.", fg="#666", justify="left").pack(fill=X, padx=6, pady=4)

        # 3. Gambar & Audio
        box_media = ttk.LabelFrame(top, text="3. Gambar & Audio")
        box_media.grid(row=0, column=2, sticky="nsew", padx=4, pady=4)
        Button(box_media, text="Generate Gambar Storyboard (AI)", command=self.generate_images_ui, bg="#eef7ff").pack(fill=X, padx=6, pady=2)
        Button(box_media, text="Generate TTS Scene Terpilih", command=self.generate_scene_tts).pack(fill=X, padx=6, pady=2)
        Label(box_media, text="Gambar: pilih AI (internet) atau placeholder.\nAudio: pakai TTS / file manual per scene.", fg="#666", justify="left").pack(fill=X, padx=6, pady=6)

        # 4. Render
        box_render = ttk.LabelFrame(top, text="4. Render Video")
        box_render.grid(row=0, column=3, sticky="nsew", padx=4, pady=4)
        Button(box_render, text="▶ Render Video Lokal (MP4)", command=self.start_render, bg="#dff3df").pack(fill=X, padx=6, pady=2)
        Button(box_render, text="Buka Folder Output", command=self.open_output_folder).pack(fill=X, padx=6, pady=2)
        Label(box_render, text="Output pakai FFmpeg + Ken Burns + TTS + BGM.", fg="#666", justify="left").pack(fill=X, padx=6, pady=6)

        # 5. Colab / Google
        box_colab = ttk.LabelFrame(top, text="5. Google Colab (GPU)")
        box_colab.grid(row=0, column=4, sticky="nsew", padx=4, pady=4)
        Button(box_colab, text="Generate Notebook Colab", command=self.generate_notebook).pack(fill=X, padx=6, pady=2)
        Button(box_colab, text="Buka Google Colab", command=self.open_colab).pack(fill=X, padx=6, pady=2)
        Label(box_colab, text="Auth aman: login akun Google kamu sendiri\ndi browser/Colab (tanpa password di app).", fg="#666", justify="left").pack(fill=X, padx=6, pady=6)

        # 6. App / Update
        box_app = ttk.LabelFrame(top, text="6. Aplikasi")
        box_app.grid(row=0, column=5, sticky="nsew", padx=4, pady=4)
        Button(box_app, text="Pengaturan / Koneksi Akun", command=self.open_settings).pack(fill=X, padx=6, pady=2)
        Button(box_app, text="Buat Shortcut Desktop", command=self.create_desktop_shortcut).pack(fill=X, padx=6, pady=2)
        Button(box_app, text="Cek Update", command=self.check_update_ui).pack(fill=X, padx=6, pady=2)
        Button(box_app, text="Terapkan Update (git pull)", command=self.apply_update_ui).pack(fill=X, padx=6, pady=2)

        # Main paned
        main = Frame(self.root, padx=8, pady=4)
        main.grid(row=2, column=0, sticky="nsew")
        main.columnconfigure(1, weight=1)
        main.columnconfigure(2, weight=2)
        main.rowconfigure(0, weight=1)

        # Left: scene list
        left = Frame(main)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        left.rowconfigure(2, weight=1)

        Label(left, text="Scene", font=("Segoe UI", 10, "bold")).grid(row=0, column=0, sticky="w")
        btns = Frame(left)
        btns.grid(row=1, column=0, sticky="ew", pady=2)
        Button(btns, text="+ Tambah", command=self.add_scene).pack(side=LEFT, padx=2)
        Button(btns, text="Duplikat", command=self.duplicate_scene).pack(side=LEFT, padx=2)
        Button(btns, text="Hapus", command=self.delete_scene).pack(side=LEFT, padx=2)
        Button(btns, text="↑", width=3, command=self.move_scene_up).pack(side=LEFT, padx=2)
        Button(btns, text="↓", width=3, command=self.move_scene_down).pack(side=LEFT, padx=2)

        list_frame = Frame(left)
        list_frame.grid(row=2, column=0, sticky="nsew")
        list_frame.rowconfigure(0, weight=1)
        list_frame.columnconfigure(0, weight=1)
        self.scene_list = Listbox(list_frame, selectmode=SINGLE, width=32, exportselection=False)
        self.scene_list.grid(row=0, column=0, sticky="nsew")
        sb = Scrollbar(list_frame, orient="vertical", command=self.scene_list.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.scene_list.config(yscrollcommand=sb.set)
        self.scene_list.bind("<<ListboxSelect>>", self.on_scene_select)

        # Middle: scene editor
        mid = Frame(main)
        mid.grid(row=0, column=1, sticky="nsew", padx=6)
        mid.columnconfigure(1, weight=1)

        Label(mid, text="Detail Scene", font=("Segoe UI", 10, "bold")).grid(row=0, column=0, columnspan=3, sticky="w")

        row = 1
        Label(mid, text="Judul scene").grid(row=row, column=0, sticky="w")
        self.scene_title_var = StringVar()
        Entry(mid, textvariable=self.scene_title_var).grid(row=row, column=1, columnspan=2, sticky="ew", pady=2)

        row += 1
        Label(mid, text="Durasi (detik)").grid(row=row, column=0, sticky="w")
        self.scene_dur_var = StringVar(value="5")
        Entry(mid, textvariable=self.scene_dur_var, width=10).grid(row=row, column=1, sticky="w", pady=2)
        self.scene_kb_var = BooleanVar(value=True)
        ttk.Checkbutton(mid, text="Ken Burns (zoom halus)", variable=self.scene_kb_var).grid(row=row, column=2, sticky="w")

        row += 1
        Label(mid, text="Narasi / Teks").grid(row=row, column=0, sticky="nw")
        self.scene_narration = Text(mid, height=6, wrap="word")
        self.scene_narration.grid(row=row, column=1, columnspan=2, sticky="ew", pady=2)

        row += 1
        Label(mid, text="Prompt Gambar (untuk AI/Colab)").grid(row=row, column=0, sticky="nw")
        self.scene_prompt = Text(mid, height=5, wrap="word")
        self.scene_prompt.grid(row=row, column=1, columnspan=2, sticky="ew", pady=2)

        row += 1
        Label(mid, text="File Gambar (opsional)").grid(row=row, column=0, sticky="w")
        self.scene_image_var = StringVar()
        Entry(mid, textvariable=self.scene_image_var).grid(row=row, column=1, sticky="ew", pady=2)
        Button(mid, text="Pilih...", command=self.pick_scene_image).grid(row=row, column=2, sticky="w")

        row += 1
        Label(mid, text="File Audio (opsional)").grid(row=row, column=0, sticky="w")
        self.scene_audio_var = StringVar()
        Entry(mid, textvariable=self.scene_audio_var).grid(row=row, column=1, sticky="ew", pady=2)
        Button(mid, text="Pilih...", command=self.pick_scene_audio).grid(row=row, column=2, sticky="w")

        row += 1
        Button(mid, text="Terapkan ke Scene Terpilih", command=self.apply_scene_changes, bg="#d9f2d9").grid(row=row, column=1, sticky="w", pady=8)
        Button(mid, text="Generate TTS Scene Ini", command=self.generate_scene_tts).grid(row=row, column=2, sticky="w", pady=8)

        # Right: project settings + render
        right = Frame(main)
        right.grid(row=0, column=2, sticky="nsew", padx=(6, 0))
        right.columnconfigure(1, weight=1)

        Label(right, text="Pengaturan Proyek", font=("Segoe UI", 10, "bold")).grid(row=0, column=0, columnspan=2, sticky="w")

        r = 1
        Label(right, text="Nama proyek").grid(row=r, column=0, sticky="w")
        self.proj_name_var = StringVar()
        Entry(right, textvariable=self.proj_name_var).grid(row=r, column=1, sticky="ew", pady=2)

        r += 1
        Label(right, text="Deskripsi").grid(row=r, column=0, sticky="w")
        self.proj_desc_var = StringVar()
        Entry(right, textvariable=self.proj_desc_var).grid(row=r, column=1, sticky="ew", pady=2)

        r += 1
        Label(right, text="Target durasi (menit)").grid(row=r, column=0, sticky="w")
        self.proj_target_var = StringVar(value="12")
        Entry(right, textvariable=self.proj_target_var, width=10).grid(row=r, column=1, sticky="w", pady=2)

        r += 1
        Label(right, text="Style").grid(row=r, column=0, sticky="w")
        self.style_var = StringVar(value="anak")
        style_box = ttk.Combobox(right, textvariable=self.style_var, values=["anak", "film_pendek", "umum"], state="readonly", width=20)
        style_box.grid(row=r, column=1, sticky="w", pady=2)

        r += 1
        Label(right, text="Resolusi").grid(row=r, column=0, sticky="w")
        res_frame = Frame(right)
        res_frame.grid(row=r, column=1, sticky="w")
        self.width_var = StringVar(value="1280")
        self.height_var = StringVar(value="720")
        Entry(res_frame, textvariable=self.width_var, width=6).pack(side=LEFT)
        Label(res_frame, text="x").pack(side=LEFT, padx=4)
        Entry(res_frame, textvariable=self.height_var, width=6).pack(side=LEFT)
        Label(res_frame, text=" FPS").pack(side=LEFT, padx=(10, 2))
        self.fps_var = StringVar(value="30")
        Entry(res_frame, textvariable=self.fps_var, width=5).pack(side=LEFT)

        r += 1
        Label(right, text="Voice TTS").grid(row=r, column=0, sticky="w")
        self.voice_var = StringVar(value=self.settings.tts_voice)
        ttk.Combobox(right, textvariable=self.voice_var, values=RECOMMENDED_VOICES, width=30).grid(row=r, column=1, sticky="w", pady=2)

        r += 1
        Label(right, text="Musik latar (BGM)").grid(row=r, column=0, sticky="w")
        bgm_frame = Frame(right)
        bgm_frame.grid(row=r, column=1, sticky="ew", pady=2)
        bgm_frame.columnconfigure(0, weight=1)
        self.bgm_var = StringVar()
        Entry(bgm_frame, textvariable=self.bgm_var).grid(row=0, column=0, sticky="ew")
        Button(bgm_frame, text="Pilih...", command=self.pick_bgm).grid(row=0, column=1, padx=4)

        r += 1
        Label(right, text="Volume BGM (0-1)").grid(row=r, column=0, sticky="w")
        self.bgm_vol_var = StringVar(value="0.15")
        Entry(right, textvariable=self.bgm_vol_var, width=8).grid(row=r, column=1, sticky="w", pady=2)

        r += 1
        Label(right, text="Total durasi scene").grid(row=r, column=0, sticky="w")
        self.total_dur_var = StringVar(value="0 detik")
        Label(right, textvariable=self.total_dur_var, fg="#444").grid(row=r, column=1, sticky="w")

        r += 1
        Button(right, text="Terapkan Pengaturan Proyek", command=self.apply_project_settings).grid(row=r, column=1, sticky="w", pady=6)

        # Render section
        r += 1
        Label(right, text="Render / Export", font=("Segoe UI", 10, "bold")).grid(row=r, column=0, columnspan=2, sticky="w", pady=(12, 2))

        r += 1
        Label(right, text="Output MP4").grid(row=r, column=0, sticky="w")
        out_frame = Frame(right)
        out_frame.grid(row=r, column=1, sticky="ew", pady=2)
        out_frame.columnconfigure(0, weight=1)
        self.output_var = StringVar(value=str(OUTPUT_DIR / "output.mp4"))
        Entry(out_frame, textvariable=self.output_var).grid(row=0, column=0, sticky="ew")
        Button(out_frame, text="Pilih...", command=self.pick_output).grid(row=0, column=1, padx=4)

        r += 1
        render_btns = Frame(right)
        render_btns.grid(row=r, column=0, columnspan=2, sticky="w", pady=6)
        self.render_btn = Button(render_btns, text="▶ Render Video Lokal", command=self.start_render, bg="#cfe8ff", width=22)
        self.render_btn.pack(side=LEFT, padx=4)
        Button(render_btns, text="Buka Folder Output", command=self.open_output_folder).pack(side=LEFT, padx=4)

        r += 1
        self.progress_var = StringVar(value="Siap.")
        Label(right, textvariable=self.progress_var, fg="#225").grid(row=r, column=0, columnspan=2, sticky="w")

        r += 1
        self.progress_bar = ttk.Progressbar(right, orient="horizontal", mode="determinate", maximum=100)
        self.progress_bar.grid(row=r, column=0, columnspan=2, sticky="ew", pady=4)

        # Bottom: log
        self.root.rowconfigure(3, weight=0)
        bottom = Frame(self.root, padx=8, pady=4)
        bottom.grid(row=3, column=0, sticky="ew")
        bottom.columnconfigure(0, weight=1)
        Label(bottom, text="Log").grid(row=0, column=0, sticky="w")
        self.log_text = Text(bottom, height=7, wrap="word", bg="#111", fg="#d6f5d6")
        self.log_text.grid(row=1, column=0, sticky="ew")

    def _account_label(self) -> str:
        g = (self.settings.google_account_email or "").strip() or "(belum diset)"
        ai = self.settings.ai_provider or "gemini"
        if self.settings.ai_connected:
            ai_name = (self.settings.gemini_account_email if ai == "gemini" else self.settings.chatgpt_account_email) or "terhubung"
            ai_status = f"AI: {ai} ({ai_name})"
        else:
            ai_status = f"AI: {ai} (belum dihubungkan)"
        return f"Google: {g} | {ai_status}"

    def log(self, msg: str) -> None:
        self.log_text.insert(END, msg.rstrip() + "\n")
        self.log_text.see(END)
        self.root.update_idletasks()

    # ---------------- Project ops ----------------
    def _load_project_into_ui(self):
        p = self.project
        self.proj_name_var.set(p.name)
        self.proj_desc_var.set(p.description)
        self.proj_target_var.set(str(p.target_duration_min))
        self.style_var.set(p.render.style)
        self.width_var.set(str(p.render.width))
        self.height_var.set(str(p.render.height))
        self.fps_var.set(str(p.render.fps))
        self.voice_var.set(p.render.voice)
        self.bgm_var.set(p.bgm_path)
        self.bgm_vol_var.set(str(p.render.bgm_volume))
        self._refresh_scene_list()
        self._update_total_duration()
        default_out = project_store.project_videos_dir(p) / f"{slugify(p.name) or 'output'}.mp4"
        self.output_var.set(str(default_out))
        self.log(f"Proyek dimuat: {p.name} ({len(p.scenes)} scene)")

    def _refresh_scene_list(self):
        self.scene_list.delete(0, END)
        for i, s in enumerate(self.project.scenes):
            label = f"{i+1:02d}. {s.title} ({s.duration_sec:.0f}s)"
            self.scene_list.insert(END, label)

    def _update_total_duration(self):
        total = self.project.total_duration_sec()
        m = int(total // 60)
        s = int(total % 60)
        self.total_dur_var.set(f"{total:.1f} detik ({m}m {s}s) — {len(self.project.scenes)} scene")

    def _collect_project_settings(self):
        p = self.project
        p.name = self.proj_name_var.get().strip() or "Proyek"
        p.description = self.proj_desc_var.get().strip()
        try:
            p.target_duration_min = float(self.proj_target_var.get())
        except Exception:
            p.target_duration_min = 1.0
        p.render.style = self.style_var.get().strip() or "anak"
        try:
            p.render.width = int(self.width_var.get())
            p.render.height = int(self.height_var.get())
            p.render.fps = int(self.fps_var.get())
        except Exception:
            pass
        p.render.voice = self.voice_var.get().strip() or self.settings.tts_voice
        p.bgm_path = self.bgm_var.get().strip()
        try:
            p.render.bgm_volume = float(self.bgm_vol_var.get())
        except Exception:
            pass

    def apply_project_settings(self):
        self._collect_project_settings()
        self._update_total_duration()
        self.log("Pengaturan proyek diterapkan.")

    def new_kids_project(self):
        name = self._ask_string("Proyek Lagu Anak", "Judul lagu/animasi:", "Lagu Anak Ceria")
        if name is None:
            return
        theme = self._ask_string("Proyek Lagu Anak", "Tema (mis. hewan, angka, kebersihan):", "hewan")
        if theme is None:
            return
        dur = self._ask_string("Proyek Lagu Anak", "Target durasi (menit):", "12")
        if dur is None:
            return
        try:
            dur_min = float(dur)
        except Exception:
            dur_min = 12.0
        self.project = build_kids_song_project(name, theme or "ceria", dur_min)
        self.project.render.voice = self.voice_var.get() or self.settings.tts_voice
        self.current_project_path = None
        self.selected_scene_index = None
        self._load_project_into_ui()
        self.log(f"Template lagu anak dibuat: {dur_min} menit, {len(self.project.scenes)} scene. Edit narasi/prompt sesuai kebutuhan.")

    def new_film_project(self):
        name = self._ask_string("Film Pendek", "Judul film:", "Petualangan Kecil")
        if name is None:
            return
        theme = self._ask_string("Film Pendek", "Tema cerita:", "persahabatan")
        if theme is None:
            return
        dur = self._ask_string("Film Pendek", "Target durasi (menit):", "5")
        if dur is None:
            return
        try:
            dur_min = float(dur)
        except Exception:
            dur_min = 5.0
        self.project = build_short_film_project(name, theme or "petualangan", dur_min)
        self.project.render.voice = self.voice_var.get() or self.settings.tts_voice
        self.current_project_path = None
        self.selected_scene_index = None
        self._load_project_into_ui()
        self.log(f"Template film pendek dibuat: {dur_min} menit, {len(self.project.scenes)} scene.")

    def _ask_string(self, title: str, prompt: str, initial: str = "") -> str | None:
        return simpledialog.askstring(title, prompt, initialvalue=initial, parent=self.root)

    def open_project(self):
        path = filedialog.askopenfilename(
            title="Buka Proyek",
            initialdir=str(PROJECTS_DIR),
            filetypes=[("JSON Project", "*.json"), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            self.project = Project.load(Path(path))
            self.current_project_path = Path(path)
            self.selected_scene_index = None
            self._load_project_into_ui()
        except Exception as e:
            messagebox.showerror("Gagal buka proyek", str(e))

    def save_project(self):
        self._collect_project_settings()
        self._apply_scene_from_ui(quiet=True)
        try:
            if not self.current_project_path:
                # auto-save ke folder khusus proyek: projects/<slug>/project.json
                self.current_project_path = project_store.project_json_path(self.project)
            project_store.save_project(self.project, self.current_project_path)
            self.log(f"Proyek disimpan: {self.current_project_path}")
        except Exception as e:
            messagebox.showerror("Gagal simpan", str(e))

    def save_project_as(self):
        self._collect_project_settings()
        self._apply_scene_from_ui(quiet=True)
        pdir = project_store.project_dir(self.project)
        path = filedialog.asksaveasfilename(
            title="Simpan Proyek",
            initialdir=str(pdir),
            initialfile="project.json",
            defaultextension=".json",
            filetypes=[("JSON Project", "*.json")],
        )
        if not path:
            return
        try:
            self.current_project_path = project_store.save_project(self.project, Path(path))
            self.log(f"Proyek disimpan: {self.current_project_path}")
        except Exception as e:
            messagebox.showerror("Gagal simpan", str(e))

    # ---------------- Scene ops ----------------
    def on_scene_select(self, _event=None):
        sel = self.scene_list.curselection()
        if not sel:
            return
        idx = int(sel[0])
        if idx == self.selected_scene_index:
            return
        self._apply_scene_from_ui(quiet=True)  # save previous edits
        self._load_scene_into_editor(idx)

    def _load_scene_into_editor(self, idx: int):
        if idx < 0 or idx >= len(self.project.scenes):
            return
        self.selected_scene_index = idx
        s = self.project.scenes[idx]
        self.scene_title_var.set(s.title)
        self.scene_dur_var.set(str(s.duration_sec))
        self.scene_kb_var.set(bool(s.ken_burns))
        self.scene_narration.delete("1.0", END)
        self.scene_narration.insert("1.0", s.narration)
        self.scene_prompt.delete("1.0", END)
        self.scene_prompt.insert("1.0", s.image_prompt)
        self.scene_image_var.set(s.image_path)
        self.scene_audio_var.set(s.audio_path)

    def _apply_scene_from_ui(self, quiet: bool = False):
        if self.selected_scene_index is None:
            return
        idx = self.selected_scene_index
        if idx < 0 or idx >= len(self.project.scenes):
            return
        s = self.project.scenes[idx]
        s.title = self.scene_title_var.get().strip() or f"Scene {idx+1}"
        try:
            s.duration_sec = max(0.5, float(self.scene_dur_var.get()))
        except Exception:
            if not quiet:
                messagebox.showwarning("Durasi tidak valid", "Durasi harus angka (detik).")
        s.ken_burns = bool(self.scene_kb_var.get())
        s.narration = self.scene_narration.get("1.0", END).strip()
        s.image_prompt = self.scene_prompt.get("1.0", END).strip()
        s.image_path = self.scene_image_var.get().strip()
        s.audio_path = self.scene_audio_var.get().strip()
        # refresh list label
        self.scene_list.delete(idx)
        self.scene_list.insert(idx, f"{idx+1:02d}. {s.title} ({s.duration_sec:.0f}s)")
        self.scene_list.selection_set(idx)
        self._update_total_duration()

    def apply_scene_changes(self):
        self._apply_scene_from_ui(quiet=False)
        self.log("Perubahan scene diterapkan.")

    def add_scene(self):
        self._apply_scene_from_ui(quiet=True)
        s = Scene(title=f"Scene {len(self.project.scenes)+1}", duration_sec=6.0)
        self.project.scenes.append(s)
        self._refresh_scene_list()
        self.scene_list.selection_clear(0, END)
        self.scene_list.selection_set(END)
        self.on_scene_select()
        self._update_total_duration()

    def duplicate_scene(self):
        self._apply_scene_from_ui(quiet=True)
        if self.selected_scene_index is None:
            return
        src = self.project.scenes[self.selected_scene_index]
        data = src.to_dict()
        data["id"] = ""  # will be regenerated
        new = Scene.from_dict(data)
        new.id = __import__("uuid").uuid4().hex[:10]
        new.title = src.title + " (copy)"
        self.project.scenes.insert(self.selected_scene_index + 1, new)
        self._refresh_scene_list()
        self.scene_list.selection_clear(0, END)
        self.scene_list.selection_set(self.selected_scene_index + 1)
        self.on_scene_select()
        self._update_total_duration()

    def delete_scene(self):
        if self.selected_scene_index is None:
            return
        idx = self.selected_scene_index
        if not messagebox.askyesno("Hapus scene", f"Hapus scene '{self.project.scenes[idx].title}'?"):
            return
        del self.project.scenes[idx]
        self.selected_scene_index = None
        self._refresh_scene_list()
        self._clear_scene_editor()
        self._update_total_duration()

    def move_scene_up(self):
        idx = self.selected_scene_index
        if idx is None or idx <= 0:
            return
        self._apply_scene_from_ui(quiet=True)
        self.project.scenes[idx-1], self.project.scenes[idx] = self.project.scenes[idx], self.project.scenes[idx-1]
        self._refresh_scene_list()
        new_idx = idx - 1
        self.selected_scene_index = None
        self.scene_list.selection_clear(0, END)
        self.scene_list.selection_set(new_idx)
        self.scene_list.activate(new_idx)
        self._load_scene_into_editor(new_idx)

    def move_scene_down(self):
        idx = self.selected_scene_index
        if idx is None or idx >= len(self.project.scenes) - 1:
            return
        self._apply_scene_from_ui(quiet=True)
        self.project.scenes[idx+1], self.project.scenes[idx] = self.project.scenes[idx], self.project.scenes[idx+1]
        self._refresh_scene_list()
        new_idx = idx + 1
        self.selected_scene_index = None
        self.scene_list.selection_clear(0, END)
        self.scene_list.selection_set(new_idx)
        self.scene_list.activate(new_idx)
        self._load_scene_into_editor(new_idx)

    def _clear_scene_editor(self):
        self.scene_title_var.set("")
        self.scene_dur_var.set("5")
        self.scene_kb_var.set(True)
        self.scene_narration.delete("1.0", END)
        self.scene_prompt.delete("1.0", END)
        self.scene_image_var.set("")
        self.scene_audio_var.set("")

    def pick_scene_image(self):
        p = filedialog.askopenfilename(title="Pilih gambar", filetypes=[("Images", "*.png *.jpg *.jpeg *.webp *.bmp"), ("All", "*.*")])
        if p:
            self.scene_image_var.set(p)

    def pick_scene_audio(self):
        p = filedialog.askopenfilename(title="Pilih audio", filetypes=[("Audio", "*.mp3 *.wav *.m4a *.ogg *.aac"), ("All", "*.*")])
        if p:
            self.scene_audio_var.set(p)

    def pick_bgm(self):
        p = filedialog.askopenfilename(title="Pilih musik latar", filetypes=[("Audio", "*.mp3 *.wav *.m4a *.ogg *.aac"), ("All", "*.*")])
        if p:
            self.bgm_var.set(p)

    def pick_output(self):
        p = filedialog.asksaveasfilename(title="Simpan video sebagai", defaultextension=".mp4", filetypes=[("MP4", "*.mp4")])
        if p:
            self.output_var.set(p)

    # ---------------- TTS ----------------
    def generate_scene_tts(self):
        if self.selected_scene_index is None:
            messagebox.showinfo("Pilih scene", "Pilih scene dulu.")
            return
        self._apply_scene_from_ui(quiet=True)
        scene = self.project.scenes[self.selected_scene_index]
        text = scene.narration.strip()
        if not text:
            messagebox.showwarning("Narasi kosong", "Isi narasi dulu.")
            return
        out = ensure_unique_path(OUTPUT_DIR / "tts" / f"{slugify(scene.title)}.mp3")
        out.parent.mkdir(parents=True, exist_ok=True)
        self.log(f"Generate TTS untuk scene '{scene.title}'...")

        def worker():
            try:
                from .tts import generate_tts
                generate_tts(text, out, voice=self.voice_var.get() or self.settings.tts_voice, rate=self.settings.tts_rate)
                self._progress_queue.put(("log", f"TTS tersimpan: {out}"))
                scene.audio_path = str(out)
                self._progress_queue.put(("set_audio", str(out)))
            except Exception as e:
                self._progress_queue.put(("error", f"Gagal TTS: {e}"))

        threading.Thread(target=worker, daemon=True).start()

    # ---------------- Render ----------------
    def start_render(self):
        if self._rendering:
            messagebox.showinfo("Sedang render", "Render sedang berjalan. Tunggu sampai selesai.")
            return
        self._collect_project_settings()
        self._apply_scene_from_ui(quiet=True)
        if not self.project.scenes:
            messagebox.showwarning("Tidak ada scene", "Tambahkan minimal 1 scene.")
            return
        out = Path(self.output_var.get().strip() or (OUTPUT_DIR / "output.mp4"))
        out.parent.mkdir(parents=True, exist_ok=True)

        self._rendering = True
        self.render_btn.config(state="disabled")
        self.progress_bar["value"] = 0
        self.progress_var.set("Mulai render...")
        self.log(f"=== RENDER DIMULAI: {self.project.name} ===")
        self.log(f"Output: {out}")

        project = self.project
        ffmpeg_path = self.settings.ffmpeg_path

        def worker():
            try:
                def cb(pct, msg):
                    self._progress_queue.put(("progress", pct, msg))
                render_project(project, out, ffmpeg_path=ffmpeg_path, progress_cb=cb)
                self._progress_queue.put(("done", str(out)))
            except Exception as e:
                self._progress_queue.put(("error", str(e)))
            finally:
                self._progress_queue.put(("render_finished", None))

        threading.Thread(target=worker, daemon=True).start()

    def _poll_progress(self):
        try:
            while True:
                item = self._progress_queue.get_nowait()
                kind = item[0]
                if kind == "progress":
                    _, pct, msg = item
                    self.progress_bar["value"] = pct
                    self.progress_var.set(msg)
                    self.log(msg)
                elif kind == "log":
                    self.log(item[1])
                elif kind == "info":
                    messagebox.showinfo("Info", str(item[1]))
                elif kind == "set_project":
                    p = item[1]
                    self.project = p
                    self.current_project_path = None
                    self.selected_scene_index = None
                    self._load_project_into_ui()
                    self.log(f"Storyboard AI siap: {p.name} ({len(p.scenes)} scene)")
                    messagebox.showinfo("Selesai", f"Storyboard AI berhasil dibuat: {p.name} ({len(p.scenes)} scene).")
                elif kind == "error":
                    self.log("ERROR: " + str(item[1]))
                    messagebox.showerror("Error", str(item[1]))
                elif kind == "done":
                    self.progress_bar["value"] = 100
                    self.progress_var.set(f"Selesai: {item[1]}")
                    self.log(f"=== RENDER SELESAI: {item[1]} ===")
                    self._refresh_dashboard_if_open()
                    messagebox.showinfo("Selesai", f"Video berhasil dibuat:\n{item[1]}")
                elif kind == "done_images":
                    self.progress_bar["value"] = 100
                    self.progress_var.set(f"Gambar siap: {item[1]}")
                    self.log(f"Gambar selesai: {item[1]}")
                    self._refresh_scene_list()
                    self._refresh_dashboard_if_open()
                    messagebox.showinfo("Selesai", f"Gambar dibuat di:\n{item[1]}\n\nScene sudah di-link ke gambar. Kamu bisa lanjut Render Video atau cek Dashboard Proyek.")
                elif kind == "render_finished":
                    self._rendering = False
                    self.render_btn.config(state="normal")
                elif kind == "set_audio":
                    self.scene_audio_var.set(item[1])
        except queue.Empty:
            pass
        self.root.after(200, self._poll_progress)

    # ---------------- Storyboard / Images / Update ----------------
    def generate_storyboard_ui(self):
        name = self._ask_string("Storyboard", "Judul video:", self.proj_name_var.get() or "Video Baru")
        if name is None:
            return
        theme = self._ask_string("Storyboard", "Tema/topik cerita:", "petualangan hewan")
        if theme is None:
            return
        dur = self._ask_string("Storyboard", "Target durasi (menit):", self.proj_target_var.get() or "12")
        if dur is None:
            return
        style = self.style_var.get() or "anak"
        audience = "anak-anak" if style == "anak" else "umum"
        try:
            dur_min = float(dur)
        except Exception:
            dur_min = 12.0
        req = StoryRequest(
            title=name,
            theme=theme,
            audience=audience,
            style=style,
            total_minutes=dur_min,
            tone="ceria, edukatif, positif" if style == "anak" else "sinematik, emosional",
        )
        self.project = generate_storyboard(req)
        self.project.render.voice = self.voice_var.get() or self.settings.tts_voice
        self.current_project_path = None
        self.selected_scene_index = None
        self._load_project_into_ui()
        self.log(f"Storyboard dibuat: {len(self.project.scenes)} scene, target {dur_min} menit. Silakan edit narasi/prompt per scene.")

    def generate_images_ui(self):
        self._collect_project_settings()
        self._apply_scene_from_ui(quiet=True)
        if not self.project.scenes:
            messagebox.showwarning("Tidak ada scene", "Buat storyboard / tambah scene dulu.")
            return
        # Ask mode
        use_ai = messagebox.askyesno(
            "Generate Gambar",
            "Generate gambar STORYBOARD AI (butuh internet, gratis via Pollinations)?\n\n"
            "Yes = AI gambar storyboard (nyata)\n"
            "No  = Placeholder slide teks saja"
        )
        out_dir = project_store.project_images_dir(self.project)
        self.log(f"Generate gambar ke: {out_dir} ({'AI Pollinations' if use_ai else 'placeholder'})")

        def worker():
            try:
                def cb(pct, msg):
                    self._progress_queue.put(("progress", pct, msg))
                if use_ai:
                    n = generate_images_pollinations(self.project, out_dir, width=self.project.render.width, height=self.project.render.height, progress_cb=cb)
                else:
                    n = generate_placeholder_images(self.project, out_dir, progress_cb=cb)
                self._progress_queue.put(("log", f"Selesai generate {n} gambar."))
                self._progress_queue.put(("done_images", str(out_dir)))
            except Exception as e:
                self._progress_queue.put(("error", f"Gagal generate gambar: {e}"))
        threading.Thread(target=worker, daemon=True).start()

    def _build_ai_prompt(self, provider_label: str):
        name = self._ask_string(f"AI Storyboard ({provider_label})", "Judul video:", self.proj_name_var.get() or "Video Baru")
        if name is None:
            return None
        theme = self._ask_string(f"AI Storyboard ({provider_label})", "Tema/topik cerita:", "petualangan hewan")
        if theme is None:
            return None
        dur = self._ask_string(f"AI Storyboard ({provider_label})", "Target durasi (menit):", self.proj_target_var.get() or "12")
        if dur is None:
            return None
        extra = self._ask_string(f"AI Storyboard ({provider_label})", "Catatan tambahan (gaya, karakter, pesan moral, dll):", "") or ""
        try:
            dur_min = float(dur)
        except Exception:
            dur_min = 12.0
        style = self.style_var.get() or "anak"
        audience = "anak-anak" if style == "anak" else "umum"
        prompt = build_chatgpt_storyboard_prompt(name, theme, style, dur_min, audience, extra)
        return name, prompt

    def _open_ai_prompt_flow(self, provider_label: str, url: str, login_note: str):
        result = self._build_ai_prompt(provider_label)
        if result is None:
            return
        name, prompt = result
        # copy to clipboard
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(prompt)
            self.root.update()
        except Exception:
            pass
        prompt_path = PROJECTS_DIR / (slugify(name) + f"-{slugify(provider_label)}-prompt.txt")
        prompt_path.write_text(prompt, encoding="utf-8")
        self.log(f"Prompt {provider_label} disimpan: {prompt_path}")
        # save local connection preference (no passwords)
        provider_key = "gemini" if "gemini" in provider_label.lower() else "chatgpt"
        self.settings.ai_provider = provider_key
        self.settings.ai_connected = True
        self.settings.save()
        self.account_label_var.set(self._account_label())
        webbrowser.open(url)
        messagebox.showinfo(
            f"Prompt siap ({provider_label})",
            "Prompt storyboard sudah disalin ke clipboard dan disimpan ke file:\n"
            f"{prompt_path}\n\n"
            "Langkah berikutnya:\n"
            f"1. Browser membuka {provider_label}. {login_note}\n"
            "2. Paste prompt (Ctrl+V) lalu kirim.\n"
            "3. Copy JSON hasil dari AI.\n"
            "4. Kembali ke aplikasi ini lalu klik 'Import JSON hasil AI (paste)'.\n\n"
            "Aman: aplikasi TIDAK menyimpan password akun kamu. Tidak pakai API key.\n"
            "Koneksi AI default disimpan lokal (config.json, tidak di-push)."
        )

    def ai_storyboard_default(self):
        provider = (self.settings.ai_provider or "gemini").lower()
        if provider == "chatgpt":
            self.ai_storyboard_chatgpt_browser()
        else:
            self.ai_storyboard_gemini_browser()

    def ai_storyboard_chatgpt_browser(self):
        """ChatGPT Web (bisa Codex/ChatGPT) - user login akun sendiri, tanpa API."""
        self._open_ai_prompt_flow(
            "ChatGPT",
            "https://chatgpt.com/",
            "Login dengan akun ChatGPT kamu sendiri (web/Codex).",
        )

    def ai_storyboard_gemini_browser(self):
        """Gemini Web - user login akun Google sendiri, tanpa API."""
        self._open_ai_prompt_flow(
            "Gemini",
            "https://gemini.google.com/app",
            "Login dengan akun Google kamu sendiri.",
        )

    def import_storyboard_json_ui(self):
        # Ask user to paste JSON
        win = tk_toplevel(self.root, "Import Storyboard JSON (dari AI)")
        win.geometry("900x600")
        Label(win, text="Paste JSON storyboard dari ChatGPT/Gemini di bawah ini, lalu klik Import:").pack(anchor="w", padx=8, pady=6)
        txt = Text(win, wrap="word")
        txt.pack(fill=BOTH, expand=True, padx=8, pady=4)
        # try load from clipboard
        try:
            clip = self.root.clipboard_get()
            if clip and "{" in clip:
                txt.insert("1.0", clip)
        except Exception:
            pass

        def do_import():
            raw = txt.get("1.0", END).strip()
            if not raw:
                messagebox.showwarning("Kosong", "Paste JSON dulu.")
                return
            try:
                p = parse_storyboard_json(raw)
                p.render.voice = self.voice_var.get() or self.settings.tts_voice
                self.project = p
                self.current_project_path = None
                self.selected_scene_index = None
                self._load_project_into_ui()
                self.log(f"Storyboard AI diimport: {p.name} ({len(p.scenes)} scene)")
                win.destroy()
                messagebox.showinfo("Import berhasil", f"Storyboard '{p.name}' berhasil diimport ({len(p.scenes)} scene).")
            except Exception as e:
                messagebox.showerror("Gagal import JSON", f"{e}\n\nPastikan yang dipaste adalah JSON storyboard yang valid.")

        Button(win, text="Import", command=do_import, bg="#d9f2d9").pack(pady=8)

    def ai_storyboard_api_ui(self):
        """Optional: generate storyboard via OpenAI-compatible API using user's own API key."""
        # quick settings prompt
        key = simpledialog.askstring("API Key", "Masukkan OpenAI API Key (disimpan lokal di config.json):", initialvalue=self.settings.openai_api_key, parent=self.root, show="*")
        if key is None:
            return
        key = key.strip()
        if not key:
            messagebox.showwarning("API Key kosong", "Isi API key dulu. Atau gunakan tombol ChatGPT Browser (tanpa API key).")
            return
        name = self._ask_string("AI Storyboard (API)", "Judul video:", self.proj_name_var.get() or "Video Baru")
        if name is None:
            return
        theme = self._ask_string("AI Storyboard (API)", "Tema/topik:", "petualangan hewan")
        if theme is None:
            return
        dur = self._ask_string("AI Storyboard (API)", "Durasi (menit):", self.proj_target_var.get() or "12")
        if dur is None:
            return
        extra = self._ask_string("AI Storyboard (API)", "Catatan tambahan:", "") or ""
        try:
            dur_min = float(dur)
        except Exception:
            dur_min = 12.0
        style = self.style_var.get() or "anak"
        audience = "anak-anak" if style == "anak" else "umum"
        # save key locally
        self.settings.openai_api_key = key
        self.settings.save()
        self.log("Memanggil API AI untuk storyboard...")

        def worker():
            try:
                p = generate_storyboard_via_openai_compatible(
                    base_url=self.settings.openai_base_url,
                    api_key=key,
                    model=self.settings.openai_model,
                    title=name, theme=theme, style=style, total_minutes=dur_min, audience=audience, extra=extra,
                )
                p.render.voice = self.settings.tts_voice
                self._progress_queue.put(("set_project", p))
            except Exception as e:
                self._progress_queue.put(("error", f"Gagal generate storyboard via API: {e}"))
        threading.Thread(target=worker, daemon=True).start()

    def export_storyboard_txt(self):
        self._collect_project_settings()
        self._apply_scene_from_ui(quiet=True)
        txt = storyboard_to_text(self.project)
        path = filedialog.asksaveasfilename(
            title="Export Storyboard",
            initialdir=str(PROJECTS_DIR),
            initialfile=slugify(self.project.name) + "-storyboard.txt",
            defaultextension=".txt",
            filetypes=[("Text", "*.txt")],
        )
        if not path:
            return
        Path(path).write_text(txt, encoding="utf-8")
        self.log(f"Storyboard diexport: {path}")
        messagebox.showinfo("Export selesai", f"Storyboard disimpan ke:\n{path}")

    def create_desktop_shortcut(self):
        ps1 = ROOT_DIR / "create_shortcut.ps1"
        if not ps1.exists():
            messagebox.showerror("Tidak ditemukan", f"Script tidak ditemukan: {ps1}")
            return
        try:
            r = subprocess.run(
                ["powershell", "-ExecutionPolicy", "Bypass", "-File", str(ps1)],
                cwd=str(ROOT_DIR), capture_output=True, text=True, timeout=60,
            )
            out = (r.stdout or "") + (r.stderr or "")
            if r.returncode == 0:
                self.log(out.strip())
                messagebox.showinfo("Shortcut dibuat", out.strip() or "Shortcut Desktop dibuat.")
            else:
                self.log(out.strip())
                messagebox.showerror("Gagal", out.strip() or "Gagal membuat shortcut.")
        except Exception as e:
            messagebox.showerror("Gagal", str(e))

    def check_update_ui(self):
        def worker():
            ok, msg = check_git_update()
            ver = get_local_version_str()
            self._progress_queue.put(("log", f"Versi lokal: {ver}"))
            self._progress_queue.put(("log", msg))
            self._progress_queue.put(("info", f"Versi lokal: {ver}\n\n{msg}"))
        threading.Thread(target=worker, daemon=True).start()

    def apply_update_ui(self):
        if not messagebox.askyesno("Update", "Terapkan update via git pull --ff-only?\n\nPastikan tidak ada perubahan lokal penting yang bentrok."):
            return
        def worker():
            ok, msg = apply_git_update()
            self._progress_queue.put(("log", msg))
            self._progress_queue.put(("info", msg))
        threading.Thread(target=worker, daemon=True).start()

    # ---------------- Colab / settings ----------------
    def open_colab(self):
        # Open Colab upload page; user logs in with their own account
        url = "https://colab.research.google.com/#create=true"
        self.log(f"Membuka Google Colab: {url}")
        self.log("Catatan: login dengan akun Google kamu di browser, lalu upload notebook yang di-generate aplikasi ini.")
        webbrowser.open(url)

    def generate_notebook(self):
        self._collect_project_settings()
        self._apply_scene_from_ui(quiet=True)
        try:
            # save project json next to notebook for convenience
            proj_path = NOTEBOOKS_DIR / (slugify(self.project.name) + ".project.json")
            self.project.save(proj_path)
            nb_path = save_colab_notebook(self.project, NOTEBOOKS_DIR / "Video_Generator_Colab.ipynb")
            self.log(f"Notebook Colab dibuat: {nb_path}")
            self.log(f"Project JSON disematkan + disimpan: {proj_path}")
            messagebox.showinfo(
                "Notebook dibuat",
                "Notebook Colab berhasil dibuat:\n"
                f"{nb_path}\n\n"
                "Langkah berikutnya:\n"
                "1. Klik 'Buka Google Colab' (login dengan akun Google kamu)\n"
                "2. Upload notebook ini (File > Upload notebook)\n"
                "3. Set runtime ke GPU (Runtime > Change runtime type > T4 GPU)\n"
                "4. Jalankan sel dari atas ke bawah. Sel 'Mount Drive' akan auth ke akun Google kamu.\n\n"
                "Aplikasi ini TIDAK menyimpan password Google kamu."
            )
        except Exception as e:
            messagebox.showerror("Gagal membuat notebook", str(e))

    def open_settings(self):
        win = tk_toplevel(self.root, "Pengaturan")

        Label(win, text="Email akun Google (hanya label, bukan password):").grid(row=0, column=0, sticky="w", padx=8, pady=4)
        email_var = StringVar(value=self.settings.google_account_email)
        Entry(win, textvariable=email_var, width=40).grid(row=0, column=1, padx=8, pady=4)

        Label(win, text="Nama folder Google Drive:").grid(row=1, column=0, sticky="w", padx=8, pady=4)
        drive_var = StringVar(value=self.settings.drive_folder_name)
        Entry(win, textvariable=drive_var, width=40).grid(row=1, column=1, padx=8, pady=4)

        Label(win, text="Path FFmpeg (ffmpeg atau path lengkap):").grid(row=2, column=0, sticky="w", padx=8, pady=4)
        ff_var = StringVar(value=self.settings.ffmpeg_path)
        Entry(win, textvariable=ff_var, width=40).grid(row=2, column=1, padx=8, pady=4)

        Label(win, text="Voice TTS default:").grid(row=3, column=0, sticky="w", padx=8, pady=4)
        voice_var = StringVar(value=self.settings.tts_voice)
        ttk.Combobox(win, textvariable=voice_var, values=RECOMMENDED_VOICES, width=38).grid(row=3, column=1, padx=8, pady=4)

        Label(win, text="TTS rate (contoh +0%, -10%, +10%):").grid(row=4, column=0, sticky="w", padx=8, pady=4)
        rate_var = StringVar(value=self.settings.tts_rate)
        Entry(win, textvariable=rate_var, width=20).grid(row=4, column=1, sticky="w", padx=8, pady=4)

        Label(win, text="OpenAI Base URL (opsional):").grid(row=5, column=0, sticky="w", padx=8, pady=4)
        base_var = StringVar(value=self.settings.openai_base_url)
        Entry(win, textvariable=base_var, width=40).grid(row=5, column=1, padx=8, pady=4)

        Label(win, text="OpenAI Model (opsional):").grid(row=6, column=0, sticky="w", padx=8, pady=4)
        model_var = StringVar(value=self.settings.openai_model)
        Entry(win, textvariable=model_var, width=40).grid(row=6, column=1, padx=8, pady=4)

        Label(win, text="OpenAI API Key (opsional, tidak dipakai default):").grid(row=7, column=0, sticky="w", padx=8, pady=4)
        key_var = StringVar(value=self.settings.openai_api_key)
        Entry(win, textvariable=key_var, width=40, show="*").grid(row=7, column=1, padx=8, pady=4)

        Label(win, text="AI Default (gemini/chatgpt):").grid(row=8, column=0, sticky="w", padx=8, pady=4)
        ai_provider_var = StringVar(value=self.settings.ai_provider or "gemini")
        ttk.Combobox(win, textvariable=ai_provider_var, values=["gemini", "chatgpt"], state="readonly", width=20).grid(row=8, column=1, sticky="w", padx=8, pady=4)

        Label(win, text="Email akun Gemini/Google (label lokal):").grid(row=9, column=0, sticky="w", padx=8, pady=4)
        gemini_email_var = StringVar(value=self.settings.gemini_account_email)
        Entry(win, textvariable=gemini_email_var, width=40).grid(row=9, column=1, padx=8, pady=4)

        Label(win, text="Email akun ChatGPT (label lokal):").grid(row=10, column=0, sticky="w", padx=8, pady=4)
        chatgpt_email_var = StringVar(value=self.settings.chatgpt_account_email)
        Entry(win, textvariable=chatgpt_email_var, width=40).grid(row=10, column=1, padx=8, pady=4)

        def save():
            self.settings.google_account_email = email_var.get().strip()
            self.settings.drive_folder_name = drive_var.get().strip() or "MarzukiVideoGenerator"
            self.settings.ffmpeg_path = ff_var.get().strip() or "ffmpeg"
            self.settings.tts_voice = voice_var.get().strip() or "id-ID-GadisNeural"
            self.settings.tts_rate = rate_var.get().strip() or "+0%"
            self.settings.openai_base_url = base_var.get().strip() or "https://api.openai.com/v1"
            self.settings.openai_model = model_var.get().strip() or "gpt-4o-mini"
            self.settings.openai_api_key = key_var.get().strip()
            self.settings.ai_provider = (ai_provider_var.get().strip() or "gemini").lower()
            self.settings.gemini_account_email = gemini_email_var.get().strip()
            self.settings.chatgpt_account_email = chatgpt_email_var.get().strip()
            # mark connected if user set a default provider (local preference)
            if self.settings.gemini_account_email or self.settings.chatgpt_account_email or self.settings.google_account_email:
                self.settings.ai_connected = True
            self.settings.save()
            self.account_label_var.set(self._account_label())
            self.voice_var.set(self.settings.tts_voice)
            self.log("Pengaturan disimpan (lokal).")
            win.destroy()

        Button(win, text="Simpan", command=save, bg="#d9f2d9").grid(row=11, column=1, sticky="e", padx=8, pady=10)
        Label(win, text="Aman: password/token TIDAK disimpan. Login Gemini/ChatGPT/Google dilakukan di browser (akun kamu sendiri).\nPengaturan ini disimpan lokal di config.json (gitignored, tidak di-push).", fg="#666", justify="left").grid(row=12, column=0, columnspan=2, sticky="w", padx=8, pady=(0,8))

    def _refresh_dashboard_if_open(self):
        win = getattr(self, "_dashboard_win", None)
        if win is not None:
            try:
                if win.winfo_exists():
                    win.refresh()
            except Exception:
                pass

    def open_dashboard(self):
        try:
            if getattr(self, "_dashboard_win", None) is not None:
                try:
                    if self._dashboard_win.winfo_exists():
                        self._dashboard_win.refresh()
                        self._dashboard_win.lift()
                        self._dashboard_win.focus_force()
                        return
                except Exception:
                    pass
            self._dashboard_win = DashboardWindow(self.root, on_open_project=self.open_project_from_path)
            self._dashboard_win.lift()
            self._dashboard_win.focus_force()
        except Exception as e:
            messagebox.showerror("Gagal buka dashboard", str(e))

    def open_project_from_path(self, path):
        try:
            p = Path(path)
            self.project = Project.load(p)
            self.current_project_path = p
            self.selected_scene_index = None
            self._load_project_into_ui()
            self.log(f"Proyek dibuka dari dashboard: {p}")
        except Exception as e:
            messagebox.showerror("Gagal buka proyek", str(e))

    def open_output_folder(self):
        out = Path(self.output_var.get().strip()).parent if self.output_var.get().strip() else project_store.project_videos_dir(self.project)
        out.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            os.startfile(str(out))  # type: ignore[attr-defined]
        else:
            webbrowser.open(out.as_uri())


def tk_toplevel(parent, title: str):
    from tkinter import Toplevel
    w = Toplevel(parent)
    w.title(title)
    w.transient(parent)
    w.grab_set()
    return w


def run_app():
    root = Tk()
    # ttk theme
    try:
        style = ttk.Style()
        if "vista" in style.theme_names():
            style.theme_use("vista")
    except Exception:
        pass
    AppUI(root)
    root.mainloop()
