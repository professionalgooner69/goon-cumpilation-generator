"""Grafische Oberflaeche (CustomTkinter) fuer den Goon Cumpilation Generator v2.

Duenne Huelle: alle Entscheidungen, die vorher im Terminal gefragt wurden,
sind hier Dropdowns, Regler und Schalter. Die Logik bleibt im Paket gcg/
(unveraendert). Start ueber start.bat.
"""
import json
import os
import queue
import subprocess
import sys
import threading
import time
from dataclasses import replace, asdict
from pathlib import Path
from tkinter import filedialog, messagebox

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

import customtkinter as ctk
from PIL import Image
import cv2

from gcg.settings import (load_settings, save_settings, settings_from_dict, SPEED_PRESETS,
                          EFFECT_NAMES, AUTO_EFFECTS, MAX_VIDEO_SECONDS, EFFECT_GROUPS,
                          EFFECT_LABEL_DE)
from gcg.media import scan_media, validate_media, auto_resolution
from gcg.audio import list_songs, song_duration, mux_audio, check_ffmpeg
from gcg.helptext import HELP
from gcg.renderer import render, ListSink
from gcg.analysis import Timeline
from gcg.analysis import analyze_song
from gcg.progression import (PHASE_PERCENT, plan_stages, summary_lines, list_presets,
                             ensure_default_presets)
from gcg import effect_presets as efp
from gcg import previews as pv

SETTINGS_FILE = BASE_DIR / "settings.json"
GUI_STATE_FILE = BASE_DIR / "gui_state.json"

NO_SONG = "Kein Lied (stummes Video)"
CUSTOM_LABEL = "Eigene Werte (Minimum / Maximum selbst festlegen)"
BEATS_LABEL = "Beat-Sync (Schnitte im Takt des Liedes)"
BEAT_OPTIONS = {"Jeder Beat": 1, "Jeder 2. Beat": 2, "Jeder 4. Beat": 4}

SPEED_DE = {
    "very_slow": ("Sehr langsam", "Ruhig, viel Zeit zum Anschauen."),
    "slow": ("Langsam", "Entspanntes Tempo."),
    "medium": ("Mittel", "Gleichmaessig, gut zu verfolgen."),
    "fast": ("Schnell", "Schnelle Schnitte."),
    "very_fast": ("Sehr schnell", "Chaotisches Flackern (stroboskopartig!)."),
}
EFFECT_DE = EFFECT_LABEL_DE
RES_OPTIONS = {
    "Automatisch (aus den Bildern)": None,
    "720 x 1280 (hochkant)": [720, 1280],
    "1080 x 1920 (hochkant)": [1080, 1920],
    "1280 x 720 (quer)": [1280, 720],
    "1920 x 1080 (quer)": [1920, 1080],
    "1080 x 1080 (quadratisch)": [1080, 1080],
}
FPS_OPTIONS = ["24", "30", "60"]
TEXT_BEAT_OPTIONS = {"Bei jedem Schnitt (wie bisher)": 0, "Jeden Beat": 1, "Alle 2 Beats": 2,
                     "Alle 4 Beats": 4, "Alle 8 Beats": 8}
GIF_LOOP_OPTIONS = {"1 Beat": 1.0, "2 Beats": 2.0, "4 Beats": 4.0}
LIVE_LEN_OPTIONS = {"3 Sekunden": 3, "5 Sekunden": 5, "8 Sekunden": 8}
PROJECT_DIR_NAME = "savefiles"
WORKER_OPTIONS = {"Automatisch (empfohlen)": 0, "1 (ein Kern)": 1, "2": 2, "3": 3, "4": 4,
                  "6": 6, "8": 8}
CLIP_OPTIONS = {
    "Wie Bilder (nur kurzer Schnitt)": (0.0, 0.0),
    "1 bis 2 Sekunden": (1.0, 2.0),
    "2 bis 4 Sekunden (Standard)": (2.0, 4.0),
    "4 bis 8 Sekunden": (4.0, 8.0),
    "8 bis 15 Sekunden": (8.0, 15.0),
}
PROG_MODES = {
    "off": "Aus (nur Texte aus dem Effekte-Tab)",
    "words_metronome": "Woerter + Metronom",
    "words_metronome_effects": "Woerter + Metronom + Effekte (pro Phase staerker)",
}
MIN_GOOD_SONG = 150          # seconds: below this the progression phases get merged
SONG_TIP = ("Tipp: Nimm ein Lied von mindestens 2 bis 3 Minuten. Die Progression (8 Phasen mit "
            "Pausen) und die Effekte kommen erst bei laengeren Liedern richtig zur Geltung. "
            "Bei kurzen Liedern werden Phasen und Pausen automatisch kuerzer (alle 8 Phasen bleiben).")
CUSTOM_PRESET = "Eigene Auswahl"
PROG_CUSTOM = "Eigene Woerter (selbst eintippen)"
PAUSE_OPTIONS = ["0", "2", "3", "4", "5", "6", "8"]
MINPHASE_OPTIONS = ["6", "8", "10", "15", "20"]


def de(x, nd=1):
    return f"{x:.{nd}f}".replace(".", ",")


def fmt_mmss(sec):
    sec = max(0, int(sec))
    return f"{sec // 60}:{sec % 60:02d}"


def fmt_time(sec):
    return f"{int(sec // 60)}:{int(sec % 60):02d}"


def open_path(p):
    try:
        os.startfile(str(p))          # Windows
    except AttributeError:
        subprocess.Popen(["xdg-open", str(p)])
    except Exception:
        pass


def reveal_file(p):
    try:
        subprocess.Popen(["explorer", "/select,", str(p)])
    except Exception:
        open_path(Path(p).parent)


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        self.title("Goon Cumpilation Generator v2  (18+)")
        self._set_icon()
        self.geometry("860x760")
        self.minsize(760, 640)

        self.s = load_settings(SETTINGS_FILE)
        self.q = queue.Queue()
        self.items = []
        self.timeline = None
        self.song_path = None
        self.song_len = None
        self.songs = {}
        self.busy = False
        self.media_checking = False
        self.cancel = threading.Event()
        self.wizard = None
        self.help_win = None
        self.live_pils, self.live_token, self.live_img = [], 0, None
        self._samples = []
        self.btn_live = None
        self.ffmpeg_info = None
        self._updating = False
        self._ana_token = 0
        self._t0 = 0.0
        self._song_menus, self._speed_frames, self._len_sliders = [], [], []
        self._prog_menus, self._prog_frames = [], []
        self._preset_menus, self._prev_labels = [], []
        self.preview_frames, self.previews_busy, self._prev_tick = {}, False, 0
        self.song_values = [NO_SONG]

        self._init_vars()
        self._build()
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.refresh_songs(initial=True)
        self.run_ffmpeg_check()
        self.check_media()
        self.after(100, self._poll)
        self.after(100, self._tick_previews)

    # ------------------------------------------------------------ vars
    def _init_vars(self):
        s = self.s
        self.speed_labels = {}        # key -> Label
        for k, p in SPEED_PRESETS.items():
            lab = f"{SPEED_DE[k][0]}  ({de(p['min'])}-{de(p['max'])} s pro Bild)"
            self.speed_labels[k] = lab
        self.speed_labels["custom"] = CUSTOM_LABEL
        self.speed_labels["beats"] = BEATS_LABEL
        self.label_to_key = {v: k for k, v in self.speed_labels.items()}

        key = s.speed if s.speed in self.speed_labels else "fast"
        self.song_var = ctk.StringVar(value=NO_SONG)
        self.song_info = ctk.StringVar(value="")
        self.media_info = ctk.StringVar(value="Pruefe Medien ...")
        self.speed_var = ctk.StringVar(value=self.speed_labels[key])
        self.speed_desc = ctk.StringVar(value="")
        inv = {v: k for k, v in BEAT_OPTIONS.items()}
        self.beat_var = ctk.StringVar(value=inv.get(s.beat_every, "Jeder 2. Beat"))
        self.min_var = ctk.DoubleVar(value=float(s.min_duration))
        self.max_var = ctk.DoubleVar(value=float(s.max_duration))
        self.min_txt = ctk.StringVar()
        self.max_txt = ctk.StringVar()
        self.full_var = ctk.BooleanVar(value=True)
        self.len_var = ctk.DoubleVar(value=float(s.target_duration))
        self.len_txt = ctk.StringVar()
        self.est_txt = ctk.StringVar()
        self.repeat_var = ctk.BooleanVar(value=bool(s.repeat_media))
        self.fx_vars = {k: ctk.BooleanVar(value=bool(s.effects.get(k, False)))
                        for k in EFFECT_NAMES}
        self.text_var = ctk.StringVar(value=", ".join(s.overlay_texts))

        # rhythm + cores
        self.sync_var = ctk.BooleanVar(value=bool(s.metronome_sync))
        inv_t = {v: k for k, v in TEXT_BEAT_OPTIONS.items()}
        self.text_beat_var = ctk.StringVar(value=inv_t.get(int(s.text_every_beats), "Alle 2 Beats"))
        inv_g = {v: k for k, v in GIF_LOOP_OPTIONS.items()}
        self.gif_loop_var = ctk.StringVar(value=inv_g.get(float(s.gif_beats_per_loop), "2 Beats"))
        self.bstrength_var = ctk.DoubleVar(value=float(s.beat_strength))
        inv_w = {v: k for k, v in WORKER_OPTIONS.items()}
        self.workers_var = ctk.StringVar(value=inv_w.get(int(s.render_workers), "Automatisch (empfohlen)"))
        self.rhythm_note = ctk.StringVar(value="")
        self.notify_var = ctk.BooleanVar(value=bool(s.notify_done))
        self.live_len_var = ctk.StringVar(value="5 Sekunden")
        self.live_start_var = ctk.DoubleVar(value=0.0)
        self.live_start_txt = ctk.StringVar(value="Start bei 0:00")
        self.live_status = ctk.StringVar(value="Noch keine Vorschau.")
        self.warn_txt = ctk.StringVar()

        # video clips
        clips = dict(CLIP_OPTIONS)
        cur_clip = (float(s.video_clip_min), float(s.video_clip_max))
        if cur_clip not in clips.values():
            clips[f"{de(cur_clip[0])} bis {de(cur_clip[1])} Sekunden (Einstellungen)"] = cur_clip
        self.clip_options = clips
        self.clip_var = ctk.StringVar(value=next(k for k, v in clips.items() if v == cur_clip))

        # effect presets
        self.preset_values = [CUSTOM_PRESET] + efp.list_presets(BASE_DIR / s.effect_presets_folder)
        self.preset_var = ctk.StringVar(value=s.effect_preset if s.effect_preset in self.preset_values
                                        else CUSTOM_PRESET)
        self.preset_desc = ctk.StringVar(value="")

        # progression
        ensure_default_presets(BASE_DIR / s.presets_folder)
        self.prog_src_labels = {}
        self.refresh_prog_sources()
        self.prog_mode_var = ctk.StringVar(value=PROG_MODES.get(s.progression_mode, PROG_MODES["off"]))
        src = s.progression_source
        self.prog_src_var = ctk.StringVar(value=next(
            (k for k, v in self.prog_src_labels.items() if v == src), "Preset: normal_preset"))
        self.pause_var = ctk.StringVar(value=str(int(s.pause_seconds)) if str(int(s.pause_seconds)) in PAUSE_OPTIONS else "4")
        self.minp_var = ctk.StringVar(value=str(int(s.min_phase_seconds)) if str(int(s.min_phase_seconds)) in MINPHASE_OPTIONS else "8")
        words = list(s.custom_phase_words) + [""] * 8
        self.custom_vars = [ctk.StringVar(value=words[i]) for i in range(8)]
        self.prog_plan_txt = ctk.StringVar()

        res_opts = dict(RES_OPTIONS)
        cur = s.resolution
        if cur and list(cur) not in res_opts.values():
            res_opts[f"{cur[0]} x {cur[1]} (aus den Einstellungen)"] = list(cur)
        self.res_options = res_opts
        cur_lab = next((k for k, v in res_opts.items() if v == (list(cur) if cur else None)),
                       "Automatisch (aus den Bildern)")
        self.res_var = ctk.StringVar(value=cur_lab)
        self.fps_var = ctk.StringVar(value=str(s.base_fps) if str(s.base_fps) in FPS_OPTIONS else "30")
        self.name_var = ctk.StringVar(value="")
        self.status_var = ctk.StringVar(value="Bereit.")

        for v in (self.song_var,):
            v.trace_add("write", lambda *a: self.on_song_change())
        for v in (self.prog_mode_var, self.prog_src_var, self.pause_var, self.minp_var):
            v.trace_add("write", lambda *a: self.refresh())
        for v in (self.sync_var, self.text_beat_var, self.gif_loop_var, self.live_len_var):
            v.trace_add("write", lambda *a: self.refresh())
        for v in (self.speed_var, self.beat_var, self.min_var, self.max_var,
                  self.full_var, self.len_var, self.repeat_var, *self.fx_vars.values()):
            v.trace_add("write", lambda *a: self.refresh())

    # ------------------------------------------------------------- UI
    def _build(self):
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(12, 4))
        logo = BASE_DIR / "logo.png"
        if logo.exists():
            try:
                self._logo_img = ctk.CTkImage(Image.open(logo), size=(44, 44))
                ctk.CTkLabel(top, text="", image=self._logo_img).pack(side="left", padx=(0, 10))
            except Exception:
                pass
        ctk.CTkLabel(top, text="Goon Cumpilation Generator", font=ctk.CTkFont(size=20, weight="bold")
                     ).pack(side="left")
        ctk.CTkButton(top, text="Assistent starten", width=150, command=self.open_wizard
                      ).pack(side="right")
        ctk.CTkButton(top, text="Hilfe", width=70, fg_color="gray35", hover_color="gray25",
                      command=self.open_help).pack(side="right", padx=(8, 0))
        ctk.CTkButton(top, text="Laden", width=70, fg_color="gray35", hover_color="gray25",
                      command=self.load_project).pack(side="right", padx=(8, 0))
        ctk.CTkButton(top, text="Speichern", width=90, fg_color="gray35",
                      hover_color="gray25", command=self.save_project).pack(side="right", padx=(8, 0))

        self.tabs = ctk.CTkTabview(self)
        self.tabs.pack(fill="both", expand=True, padx=14, pady=6)
        for t in ("Lied", "Medien", "Tempo & Laenge", "Effekte", "Progression", "Live", "Render"):
            self.tabs.add(t)
        self.build_song_section(self.tabs.tab("Lied"))
        self.build_media_section(self.tabs.tab("Medien"))
        t = self.tabs.tab("Tempo & Laenge")
        self.build_speed_section(t)
        self.build_length_section(t)
        self.build_rhythm_section(t)
        self.build_effects_scroll(self.tabs.tab("Effekte"))
        self.build_progression_scroll(self.tabs.tab("Progression"))
        self.build_live_tab(self.tabs.tab("Live"))
        self.build_render_tab(self.tabs.tab("Render"))

        ctk.CTkLabel(self, textvariable=self.status_var, anchor="w"
                     ).pack(fill="x", padx=16, pady=(0, 8))

    def _set_icon(self, win=None):
        """Window / taskbar icon (icon.ico next to gui.py). CTk resets the icon after
        start-up on Windows, so it is set again shortly afterwards."""
        win = win or self
        ico = BASE_DIR / "icon.ico"
        if not ico.exists():
            return

        def apply():
            try:
                win.iconbitmap(str(ico))
            except Exception:
                pass
        apply()
        win.after(250, apply)

    def _section_title(self, parent, text):
        ctk.CTkLabel(parent, text=text, font=ctk.CTkFont(size=14, weight="bold"), anchor="w"
                     ).pack(fill="x", pady=(8, 2))

    # --- Lied
    def build_song_section(self, parent):
        self._section_title(parent, "Lied waehlen")
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x")
        m = ctk.CTkOptionMenu(row, values=self.song_values, variable=self.song_var, width=420,
                              dynamic_resizing=False)
        m.pack(side="left")
        self._song_menus.append(m)
        ctk.CTkButton(row, text="Neu laden", width=90, command=self.refresh_songs
                      ).pack(side="left", padx=8)
        ctk.CTkButton(row, text="Ordner oeffnen", width=120,
                      command=lambda: open_path(BASE_DIR / self.s.audio_folder)
                      ).pack(side="left")
        ctk.CTkLabel(parent, textvariable=self.song_info, justify="left", anchor="w",
                     wraplength=700).pack(fill="x", pady=8)
        ctk.CTkLabel(parent, text=f"MP3-Dateien kommen in den Ordner '{self.s.audio_folder}'.",
                     text_color="gray", anchor="w").pack(fill="x")
        ctk.CTkLabel(parent, text=SONG_TIP, text_color="#e0a030", anchor="w", justify="left",
                     wraplength=680).pack(fill="x", pady=(10, 0))

    # --- Medien
    def build_media_section(self, parent):
        self._section_title(parent, "Bilder und Videos")
        ctk.CTkLabel(parent, text=f"Ordner: {BASE_DIR / self.s.download_folder}", anchor="w",
                     wraplength=700, justify="left").pack(fill="x")
        ctk.CTkLabel(parent, textvariable=self.media_info, anchor="w").pack(fill="x", pady=6)
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x")
        ctk.CTkButton(row, text="Neu pruefen", width=110, command=self.check_media).pack(side="left")
        ctk.CTkButton(row, text="Ordner oeffnen", width=120,
                      command=lambda: open_path(BASE_DIR / self.s.download_folder)
                      ).pack(side="left", padx=8)
        ctk.CTkButton(row, text="Anderen Ordner waehlen", width=170, command=self.choose_media_folder
                      ).pack(side="left")
        ctk.CTkButton(row, text="Downloader starten", width=150, command=self.start_downloader
                      ).pack(side="left", padx=8)
        ctk.CTkLabel(parent, text="Der Downloader (Reddit / Coomer) oeffnet ein eigenes Konsolenfenster.\n"
                     "Danach auf 'Neu pruefen' klicken.", text_color="gray", justify="left",
                     anchor="w").pack(fill="x", pady=8)

    # --- Tempo
    def build_speed_section(self, parent):
        self._section_title(parent, "Tempo (wie lange jedes Bild gezeigt wird)")
        ctk.CTkOptionMenu(parent, values=list(self.speed_labels.values()), variable=self.speed_var,
                          width=470, dynamic_resizing=False).pack(anchor="w")
        ctk.CTkLabel(parent, textvariable=self.speed_desc, anchor="w", justify="left",
                     wraplength=700, text_color="gray").pack(fill="x", pady=4)
        holder = ctk.CTkFrame(parent, fg_color="transparent")
        holder.pack(fill="x")
        custom = ctk.CTkFrame(holder, fg_color="transparent")
        for txt, var, tv, hi in (("Minimum", self.min_var, self.min_txt, 5),
                                 ("Maximum", self.max_var, self.max_txt, 10)):
            r = ctk.CTkFrame(custom, fg_color="transparent")
            r.pack(fill="x")
            ctk.CTkLabel(r, text=txt, width=80, anchor="w").pack(side="left")
            ctk.CTkSlider(r, from_=0.03, to=hi, number_of_steps=200, variable=var, width=320
                          ).pack(side="left", padx=6)
            ctk.CTkLabel(r, textvariable=tv, width=90).pack(side="left")
        beat = ctk.CTkFrame(holder, fg_color="transparent")
        ctk.CTkLabel(beat, text="Schnitt auf", width=80, anchor="w").pack(side="left")
        ctk.CTkOptionMenu(beat, values=list(BEAT_OPTIONS), variable=self.beat_var, width=180
                          ).pack(side="left", padx=6)
        self._speed_frames.append((custom, beat))
        self.refresh()

    # --- Takt
    def build_rhythm_section(self, parent):
        self._section_title(parent, "Im Takt (Metronom, Text, Beat-Effekte)")
        ctk.CTkSwitch(parent, text="Metronom schwingt im Takt des Liedes (BPM)",
                      variable=self.sync_var).pack(anchor="w")
        r1 = ctk.CTkFrame(parent, fg_color="transparent")
        r1.pack(fill="x", pady=3)
        ctk.CTkLabel(r1, text="Ein Metronom-Durchlauf =", width=170, anchor="w").pack(side="left")
        ctk.CTkOptionMenu(r1, values=list(GIF_LOOP_OPTIONS), variable=self.gif_loop_var,
                          width=110).pack(side="left")
        r2 = ctk.CTkFrame(parent, fg_color="transparent")
        r2.pack(fill="x", pady=3)
        ctk.CTkLabel(r2, text="Text wechselt", width=170, anchor="w").pack(side="left")
        ctk.CTkOptionMenu(r2, values=list(TEXT_BEAT_OPTIONS), variable=self.text_beat_var,
                          width=240).pack(side="left")
        r3 = ctk.CTkFrame(parent, fg_color="transparent")
        r3.pack(fill="x", pady=3)
        ctk.CTkLabel(r3, text="Stärke der Beat-Effekte", width=170, anchor="w").pack(side="left")
        ctk.CTkSlider(r3, from_=0.3, to=1.6, number_of_steps=13, variable=self.bstrength_var,
                      width=240).pack(side="left")
        ctk.CTkLabel(parent, textvariable=self.rhythm_note, anchor="w", justify="left",
                     wraplength=700, text_color="gray").pack(fill="x", pady=4)

    # --- Laenge
    def build_length_section(self, parent):
        self._section_title(parent, "Laenge des Videos")
        ctk.CTkSwitch(parent, text="So lang wie das Lied", variable=self.full_var).pack(anchor="w")
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=4)
        sl = ctk.CTkSlider(row, from_=1, to=MAX_VIDEO_SECONDS, number_of_steps=MAX_VIDEO_SECONDS - 1,
                           variable=self.len_var, width=420)
        sl.pack(side="left")
        self._len_sliders.append(sl)
        ctk.CTkLabel(row, textvariable=self.len_txt, width=130).pack(side="left", padx=8)
        ctk.CTkSwitch(parent, text="Bilder wiederholen, bis das Video zu Ende ist",
                      variable=self.repeat_var).pack(anchor="w", pady=4)
        ctk.CTkLabel(parent, textvariable=self.est_txt, anchor="w", justify="left", wraplength=700,
                     text_color="gray").pack(fill="x")
        self._section_title(parent, "Videos aus dem Medienordner")
        crow = ctk.CTkFrame(parent, fg_color="transparent")
        crow.pack(fill="x")
        ctk.CTkLabel(crow, text="Clip-Laenge", width=90, anchor="w").pack(side="left")
        ctk.CTkOptionMenu(crow, values=list(self.clip_options), variable=self.clip_var, width=300
                          ).pack(side="left")
        ctk.CTkLabel(parent, text="Ein zufaelliger Ausschnitt jedes Videos laeuft so lange. "
                     "Bei Beat-Sync ueber mehrere Beats.", text_color="gray", anchor="w"
                     ).pack(fill="x")
        self.refresh()

    # --- Effekte
    def build_effects_scroll(self, parent):
        sf = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        sf.pack(fill="both", expand=True)
        self.build_effects_section(sf)

    def build_effects_section(self, parent):
        self._section_title(parent, "Effekte (Vorschau neben jedem Schalter)")
        top = ctk.CTkFrame(parent, fg_color="transparent")
        top.pack(fill="x")
        ctk.CTkLabel(top, text="Preset", width=60, anchor="w").pack(side="left")
        m = ctk.CTkOptionMenu(top, values=self.preset_values, variable=self.preset_var, width=200,
                              command=self.on_preset_pick)
        m.pack(side="left")
        self._preset_menus.append(m)
        ctk.CTkButton(top, text="Als Preset speichern", width=150, command=self.save_effect_preset
                      ).pack(side="left", padx=8)
        ctk.CTkButton(top, text="Ordner", width=70,
                      command=lambda: open_path(BASE_DIR / self.s.effect_presets_folder)).pack(side="left")
        ctk.CTkButton(top, text="Vorschau neu", width=110,
                      command=lambda: self.build_previews(True)).pack(side="left", padx=8)
        ctk.CTkLabel(parent, textvariable=self.preset_desc, anchor="w", justify="left",
                     wraplength=680, text_color="gray").pack(fill="x", pady=(2, 6))
        cols = 4
        for gname, gnames in EFFECT_GROUPS:
            ctk.CTkLabel(parent, text=gname, font=ctk.CTkFont(size=14, weight="bold"), anchor="w"
                         ).pack(fill="x", pady=(10, 0))
            grid = ctk.CTkFrame(parent, fg_color="transparent")
            grid.pack(fill="x")
            self._effect_cards(grid, gnames, cols)
        ctk.CTkLabel(parent, text="Eigene Overlay-Dateien (GIF/Video, schwarzer Hintergrund = durchsichtig) "
                     f"kommen in den Ordner '{self.s.overlays_folder}'.", text_color="gray", anchor="w",
                     wraplength=680, justify="left").pack(fill="x", pady=(8, 0))
        ctk.CTkLabel(parent, text="Texte (mit Komma trennen):", anchor="w").pack(fill="x", pady=(8, 0))
        ctk.CTkEntry(parent, textvariable=self.text_var, width=520).pack(anchor="w")
        ctk.CTkLabel(parent, textvariable=self.warn_txt, text_color="#e0a030", anchor="w",
                     justify="left", wraplength=700).pack(fill="x", pady=8)
        self.refresh()
        self.on_preset_desc()

    def _effect_cards(self, grid, names, cols):
        for i, k in enumerate(names):
            card = ctk.CTkFrame(grid, width=160)
            card.grid(row=i // cols, column=i % cols, padx=5, pady=5, sticky="n")
            ctk.CTkLabel(card, text=EFFECT_DE[k], wraplength=140, height=34, justify="center"
                         ).pack(padx=6, pady=(6, 2))
            if k in pv.NO_PREVIEW:
                lab = ctk.CTkLabel(card, text="(eigene Dateien,\nkeine Vorschau)",
                                   width=pv.PREVIEW_W, height=pv.PREVIEW_H, text_color="gray")
            else:
                frames = self.preview_frames.get(k)
                lab = ctk.CTkLabel(card, text="" if frames else "Vorschau\nwird erzeugt ...",
                                   width=pv.PREVIEW_W, height=pv.PREVIEW_H, text_color="gray",
                                   image=frames[0] if frames else None)
                self._prev_labels.append((k, lab))
            lab.pack(padx=6, pady=2)
            ctk.CTkSwitch(card, text="An", variable=self.fx_vars[k]).pack(pady=(2, 8))

    # --- Effekt-Presets und Vorschau-GIFs
    def _preset_folder(self):
        return BASE_DIR / self.s.effect_presets_folder

    def on_preset_desc(self):
        name = self.preset_var.get()
        if name == CUSTOM_PRESET:
            self.preset_desc.set("Eigene Auswahl: schalte die Effekte selbst ein und aus.")
        else:
            self.preset_desc.set(efp.load_preset(self._preset_folder(), name)[3])

    def on_preset_pick(self, name):
        if name == CUSTOM_PRESET:
            self.on_preset_desc()
            return
        de_txt, warns = efp.apply_preset(self.s, self._preset_folder(), name)
        for k, v in self.s.effects.items():
            if k in self.fx_vars:
                self.fx_vars[k].set(bool(v))
        self.preset_desc.set(de_txt)
        for w in warns:
            self.log("Preset: " + w)
        self.refresh()

    def save_effect_preset(self):
        dlg = ctk.CTkInputDialog(text="Name des neuen Presets (z. B. mein_look):", title="Preset speichern")
        name = (dlg.get_input() or "").strip()
        if not name:
            return
        self.apply_to_settings()
        keep = {k: getattr(self.s, k) for k in efp.SETTING_KEYS}
        slug = efp.save_preset(self._preset_folder(), name, self.s.effects, keep)
        self.preset_values = [CUSTOM_PRESET] + efp.list_presets(self._preset_folder())
        for m in list(self._preset_menus):
            try:
                m.configure(values=self.preset_values)
            except Exception:
                self._preset_menus.remove(m)
        self.preset_var.set(slug)
        self.on_preset_desc()

    def build_previews(self, force=False):
        if self.previews_busy:
            return
        self.previews_busy = True
        paths = [it["path"] for it in self.items if it["kind"] == "image"][:2]
        gp = BASE_DIR / self.s.gif_path
        cache = BASE_DIR / "cache" / "previews"

        def work():
            try:
                files = pv.build_gifs(cache, paths, gp if gp.exists() else None, force)
                loaded = {n: pv.read_frames(p) for n, p in files.items()}
            except Exception as e:
                loaded, msg = {}, str(e)
                self.ui(lambda: self.log(f"Vorschau-GIFs konnten nicht erzeugt werden: {msg}"))
            self.ui(lambda: self._previews_done(loaded))

        threading.Thread(target=work, daemon=True).start()

    def _previews_done(self, loaded):
        self.previews_busy = False
        self.preview_frames = {}
        for n, frames in loaded.items():
            self.preview_frames[n] = [ctk.CTkImage(light_image=f, dark_image=f,
                                                   size=(pv.PREVIEW_W, pv.PREVIEW_H)) for f in frames]
        for name, lab in list(self._prev_labels):
            frames = self.preview_frames.get(name)
            if frames:
                try:
                    lab.configure(image=frames[0], text="")
                except Exception:
                    self._prev_labels.remove((name, lab))

    def _tick_previews(self):
        self._prev_tick += 1
        for name, lab in list(self._prev_labels):
            frames = self.preview_frames.get(name)
            if not frames:
                continue
            try:
                lab.configure(image=frames[self._prev_tick % len(frames)])
            except Exception:
                self._prev_labels.remove((name, lab))
        self.after(100, self._tick_previews)

    # --- Progression
    def refresh_prog_sources(self):
        names = list_presets(BASE_DIR / self.s.presets_folder)
        self.prog_src_labels = {f"Preset: {n}": n for n in names}
        self.prog_src_labels[PROG_CUSTOM] = "custom"
        for m in list(self._prog_menus):
            try:
                m.configure(values=list(self.prog_src_labels))
            except Exception:
                self._prog_menus.remove(m)

    def build_progression_scroll(self, parent):
        sf = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        sf.pack(fill="both", expand=True)
        self.build_progression_section(sf)

    def build_progression_section(self, parent):
        self._section_title(parent, "Progression (8 Phasen)")
        ctk.CTkLabel(parent, wraplength=680, justify="left", anchor="w", text_color="gray",
                     text="Das Video steigert sich in 8 Phasen (in Prozent der Laenge), dazwischen kommen "
                          "Pausen: PAUSE-Woerter, das Metronom steht still, die Bilder laufen weiter. "
                          "Pro Phase andere Woerter und ein schnelleres Metronom, optional staerkere Effekte."
                     ).pack(fill="x")
        ctk.CTkOptionMenu(parent, values=list(PROG_MODES.values()), variable=self.prog_mode_var,
                          width=470, dynamic_resizing=False).pack(anchor="w", pady=6)
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=2)
        ctk.CTkLabel(row, text="Woerter aus", width=130, anchor="w").pack(side="left")
        m = ctk.CTkOptionMenu(row, values=list(self.prog_src_labels), variable=self.prog_src_var, width=330)
        m.pack(side="left")
        self._prog_menus.append(m)
        ctk.CTkButton(row, text="Ordner", width=70,
                      command=lambda: open_path(BASE_DIR / self.s.presets_folder)).pack(side="left", padx=6)
        ctk.CTkButton(row, text="Neu laden", width=80, command=self.refresh_prog_sources).pack(side="left")
        row2 = ctk.CTkFrame(parent, fg_color="transparent")
        row2.pack(fill="x", pady=2)
        ctk.CTkLabel(row2, text="Pause (Sekunden)", width=130, anchor="w").pack(side="left")
        ctk.CTkOptionMenu(row2, values=PAUSE_OPTIONS, variable=self.pause_var, width=80).pack(side="left")
        ctk.CTkLabel(row2, text="  Phase mindestens (s)", anchor="w").pack(side="left")
        ctk.CTkOptionMenu(row2, values=MINPHASE_OPTIONS, variable=self.minp_var, width=80
                          ).pack(side="left", padx=6)
        holder = ctk.CTkFrame(parent, fg_color="transparent")
        holder.pack(fill="x")
        custom = ctk.CTkFrame(holder, fg_color="transparent")
        ctk.CTkLabel(custom, anchor="w", text_color="gray", text="Woerter je Phase, mit Komma getrennt "
                     "(alles wird gross geschrieben, 5 zufaellige pro Phase):").pack(fill="x", pady=(6, 2))
        for i in range(8):
            r = ctk.CTkFrame(custom, fg_color="transparent")
            r.pack(fill="x", pady=1)
            ctk.CTkLabel(r, text=f"Phase {i + 1}", width=70, anchor="w").pack(side="left")
            ctk.CTkEntry(r, textvariable=self.custom_vars[i], width=520).pack(side="left")
        self._prog_frames.append(custom)
        ctk.CTkLabel(parent, textvariable=self.prog_plan_txt, justify="left", anchor="w",
                     font=ctk.CTkFont(family="Consolas", size=12)).pack(fill="x", pady=8)
        self.refresh()

    def prog_mode_key(self):
        return next((k for k, v in PROG_MODES.items() if v == self.prog_mode_var.get()), "off")

    def prog_src_key(self):
        return self.prog_src_labels.get(self.prog_src_var.get(), "normal_preset")


    # --- Render
    def build_render_tab(self, parent):
        self._section_title(parent, "Ausgabe")
        grid = ctk.CTkFrame(parent, fg_color="transparent")
        grid.pack(fill="x")
        ctk.CTkLabel(grid, text="Aufloesung", width=110, anchor="w").grid(row=0, column=0, pady=3)
        ctk.CTkOptionMenu(grid, values=list(self.res_options), variable=self.res_var, width=300
                          ).grid(row=0, column=1, sticky="w")
        ctk.CTkLabel(grid, text="Bilder/Sekunde", width=110, anchor="w").grid(row=1, column=0, pady=3)
        ctk.CTkOptionMenu(grid, values=FPS_OPTIONS, variable=self.fps_var, width=100
                          ).grid(row=1, column=1, sticky="w")
        ctk.CTkLabel(grid, text="Dateiname", width=110, anchor="w").grid(row=2, column=0, pady=3)
        ctk.CTkEntry(grid, textvariable=self.name_var, width=300,
                     placeholder_text="leer = automatisch nummeriert").grid(row=2, column=1, sticky="w")
        ctk.CTkLabel(grid, text="CPU-Kerne", width=110, anchor="w").grid(row=3, column=0, pady=3)
        ctk.CTkOptionMenu(grid, values=list(WORKER_OPTIONS), variable=self.workers_var, width=220
                          ).grid(row=3, column=1, sticky="w")
        ctk.CTkLabel(grid, text="Mehrere Kerne rendern schneller (v. a. mit Overlays). "
                     "Kurze Videos laufen immer auf einem Kern.", text_color="gray", anchor="w"
                     ).grid(row=4, column=1, sticky="w")

        prow = ctk.CTkFrame(parent, fg_color="transparent")
        prow.pack(fill="x", pady=(8, 0))
        ctk.CTkLabel(prow, text="Projekt:", width=60, anchor="w").pack(side="left")
        ctk.CTkButton(prow, text="Speichern", width=110, command=self.save_project).pack(side="left")
        ctk.CTkButton(prow, text="Laden", width=90, command=self.load_project).pack(side="left", padx=8)
        ctk.CTkButton(prow, text="Ordner savefiles", width=130, fg_color="gray35", hover_color="gray25",
                      command=lambda: open_path(self._project_dir())).pack(side="left")
        ctk.CTkSwitch(parent, text="Ton und blinkendes Fenster, wenn das Video fertig ist",
                      variable=self.notify_var).pack(anchor="w", pady=(6, 0))
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=10)
        self.btn_prev = ctk.CTkButton(row, text="Vorschau (15 s)", width=140,
                                      command=lambda: self.start_render(True))
        self.btn_prev.pack(side="left")
        self.btn_render = ctk.CTkButton(row, text="Video rendern", width=140,
                                        command=lambda: self.start_render(False))
        self.btn_render.pack(side="left", padx=8)
        self.btn_cancel = ctk.CTkButton(row, text="Abbrechen", width=110, fg_color="#a03030",
                                        hover_color="#802020", state="disabled", command=self.cancel.set)
        self.btn_cancel.pack(side="left")
        ctk.CTkButton(row, text="Ausgabeordner oeffnen", width=170,
                      command=lambda: open_path(self._out_dir())).pack(side="right")

        self.bar = ctk.CTkProgressBar(parent)
        self.bar.set(0)
        self.bar.pack(fill="x", pady=6)
        self.log_box = ctk.CTkTextbox(parent, height=180, state="disabled")
        self.log_box.pack(fill="both", expand=True)

    # ------------------------------------------------------------ helpers
    def ui(self, fn):
        self.q.put(fn)

    def _poll(self):
        try:
            while True:
                self.q.get_nowait()()
        except queue.Empty:
            pass
        self.after(100, self._poll)

    def log(self, msg):
        self.log_box.configure(state="normal")
        self.log_box.insert("end", msg + "\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _out_dir(self):
        d = BASE_DIR / self.s.output_folder
        d.mkdir(exist_ok=True)
        return d

    def cap_seconds(self):
        return min(self.song_len, MAX_VIDEO_SECONDS) if (self.song_path and self.song_len) \
            else MAX_VIDEO_SECONDS

    def speed_key(self):
        return self.label_to_key.get(self.speed_var.get(), "fast")

    def range_for_key(self, key):
        if key in SPEED_PRESETS:
            p = SPEED_PRESETS[key]
            return p["min"], p["max"]
        lo = max(0.03, round(float(self.min_var.get()), 2))
        hi = max(lo, round(float(self.max_var.get()), 2))
        return lo, hi

    def avg_cut(self):
        key = self.speed_key()
        if key == "beats" and self.timeline and self.timeline.beats:
            return 60.0 / max(40.0, self.timeline.bpm) * BEAT_OPTIONS.get(self.beat_var.get(), 2)
        lo, hi = self.range_for_key("custom" if key == "beats" else key)
        return (lo + hi) / 2

    # ----------------------------------------------------- state refresh
    def refresh(self):
        if self._updating:
            return
        self._updating = True
        try:
            self._refresh_speed()
            self._refresh_length()
            self._refresh_misc()
            self._refresh_live()
        except Exception:
            pass
        finally:
            self._updating = False

    def _refresh_speed(self):
        key = self.speed_key()
        if key in SPEED_PRESETS:
            self.speed_desc.set(SPEED_DE[key][1])
        elif key == "custom":
            self.speed_desc.set("Du legst selbst fest, wie kurz und wie lang ein Bild maximal gezeigt wird.")
        else:
            tl = self.timeline
            if tl and tl.beats:
                sec = 60.0 / max(40.0, tl.bpm) * BEAT_OPTIONS.get(self.beat_var.get(), 2)
                self.speed_desc.set(f"Schnitte landen auf dem Beat ({tl.bpm:.0f} BPM), etwa "
                                    f"{de(sec, 2)} s pro Bild, und immer auf Drops.")
            else:
                self.speed_desc.set("Braucht ein Lied mit erfolgreicher Analyse (Tab 'Lied').")
        self.min_txt.set(f"{de(max(0.03, self.min_var.get()), 2)} s")
        self.max_txt.set(f"{de(max(0.03, self.max_var.get()), 2)} s")
        for custom, beat in list(self._speed_frames):
            try:
                if key == "custom":
                    custom.pack(fill="x")
                else:
                    custom.pack_forget()
                if key == "beats":
                    beat.pack(fill="x")
                else:
                    beat.pack_forget()
            except Exception:
                self._speed_frames.remove((custom, beat))

    def _refresh_length(self):
        cap = self.cap_seconds()
        full = self.full_var.get() and self.song_path and self.song_len
        for sl in list(self._len_sliders):
            try:
                sl.configure(from_=1, to=max(2, cap), number_of_steps=max(1, int(cap) - 1),
                             state="disabled" if full else "normal")
            except Exception:
                self._len_sliders.remove(sl)
        if full:
            self.len_var.set(float(cap))
        else:
            self.len_var.set(float(min(max(1, round(self.len_var.get())), cap)))
        n = int(round(self.len_var.get()))
        self.len_txt.set(f"{n} s  ({fmt_time(n)} min)")
        target = self.len_var.get()
        cuts = target / max(0.03, self.avg_cut())
        n_media = len(self.items)
        txt = f"Etwa {int(cuts)} Schnitte, {n_media} Datei(en) vorhanden."
        if n_media and cuts > n_media:
            txt += f" Jede Datei wuerde etwa {de(cuts / n_media)}x gezeigt."
            if not self.repeat_var.get():
                txt += "\nAchtung: Ohne Wiederholung endet das Video frueher."
        self.est_txt.set(txt)

    def _refresh_prog(self):
        custom_on = self.prog_mode_key() != "off" and self.prog_src_key() == "custom"
        for fr in list(self._prog_frames):
            try:
                fr.pack(fill="x") if custom_on else fr.pack_forget()
            except Exception:
                self._prog_frames.remove(fr)
        if self.prog_mode_key() == "off":
            self.prog_plan_txt.set("Progression ist aus.")
            return
        snaps = []
        if self.timeline:
            snaps = list(self.timeline.beats) + list(self.timeline.drops)
        stages = plan_stages(self.len_var.get(), float(self.pause_var.get()),
                             float(self.minp_var.get()), snaps)
        txt = ("Ablauf bei " + f"{int(self.len_var.get())} s Laenge:\n" + "\n".join(summary_lines(stages)))
        if self.len_var.get() < MIN_GOOD_SONG:
            txt += ("\nHinweis: Unter 2,5 Minuten werden Phasen und Pausen kuerzer. Fuer die ganze "
                    "Steigerung samt langen Pausen ist ein Lied von 3 Minuten oder mehr besser.")
        self.prog_plan_txt.set(txt)

    def _refresh_misc(self):
        self._refresh_prog()
        if not self.fx_vars["zoom"].get() and self.fx_vars["saturation"].get():
            self.fx_vars["saturation"].set(False)
        w = ""
        if self.fx_vars["strobe"].get() or self.speed_key() == "very_fast":
            w = ("Warnung: Strobe und sehr schnelle Schnitte koennen bei "
                 "Lichtempfindlichkeit (Epilepsie) Anfaelle ausloesen.")
        self.warn_txt.set(w)
        beat_fx = [k for k in ("punch", "beatpulse", "beatsplit") if self.fx_vars[k].get()]
        wants = (beat_fx or self.sync_var.get()
                 or TEXT_BEAT_OPTIONS.get(self.text_beat_var.get(), 0) > 0)
        if self.timeline and self.timeline.beats:
            self.rhythm_note.set(f"Lied erkannt: etwa {int(round(self.timeline.bpm))} BPM, "
                                 f"{len(self.timeline.drops)} Drop(s). Alles Rhythmische sitzt darauf.")
        elif wants:
            self.rhythm_note.set("Ohne analysiertes Lied gibt es keinen Takt: Metronom und Text laufen "
                                 "dann wie bisher, Beat-Effekte tun nichts. Wähle oben ein Lied.")
        else:
            self.rhythm_note.set("")

    # -------------------------------------------------------------- songs
    def refresh_songs(self, initial=False):
        audio_dir = BASE_DIR / self.s.audio_folder
        audio_dir.mkdir(exist_ok=True)
        songs = list_songs(audio_dir)
        self.songs = {p.name: p for p in songs}
        self.song_values = [NO_SONG] + list(self.songs)
        for m in list(self._song_menus):
            try:
                m.configure(values=self.song_values)
            except Exception:
                self._song_menus.remove(m)
        cur = self.song_var.get()
        want = cur
        if initial:
            try:
                want = json.loads(GUI_STATE_FILE.read_text(encoding="utf-8")).get("song", NO_SONG)
            except Exception:
                want = NO_SONG
            if want not in self.song_values:
                want = self.song_values[1] if len(self.song_values) > 1 else NO_SONG
        elif cur not in self.song_values:
            want = NO_SONG
        if want == cur:
            self.on_song_change()
        else:
            self.song_var.set(want)

    def _short_song_note(self):
        if self.song_path and self.song_len and self.song_len < MIN_GOOD_SONG:
            return (f"\n\nAchtung: Das Lied ist nur {fmt_time(self.song_len)} min lang. Fuer die Progression "
                    "und die Pausen sind mindestens 2 bis 3 Minuten besser.")
        return ""

    def on_song_change(self):
        name = self.song_var.get()
        self._ana_token += 1
        token = self._ana_token
        self.timeline = None
        if name == NO_SONG or name not in self.songs:
            self.song_path, self.song_len = None, None
            self.song_info.set("Kein Lied gewaehlt - das Video wird stumm.")
            self.refresh()
            return
        self.song_path = self.songs[name]
        self.song_len = song_duration(self.song_path)
        ln = fmt_time(self.song_len) + " min" if self.song_len else "Laenge unbekannt"
        self.song_info.set(f"Laenge: {ln}\nAnalysiere das Lied (beim ersten Mal dauert es etwas) ..."
                           + self._short_song_note())
        self.refresh()
        path = self.song_path

        def work():
            try:
                tl = analyze_song(path, BASE_DIR / "cache")
                err = None
            except Exception as e:
                tl, err = None, str(e)
            self.ui(lambda: self._analysis_done(token, tl, err, ln))

        threading.Thread(target=work, daemon=True).start()

    def _analysis_done(self, token, tl, err, ln):
        if token != self._ana_token:
            return
        self.timeline = tl
        note = self._short_song_note()
        if tl:
            drops = ", ".join(fmt_time(d) for d in tl.drops) if tl.drops else "keine gefunden"
            self.song_info.set(f"Laenge: {ln}\nTempo: {tl.bpm:.0f} BPM, {len(tl.beats)} Beats\n"
                               f"Drops bei: {drops}{note}")
        else:
            self.song_info.set(f"Laenge: {ln}\nAnalyse fehlgeschlagen: {err}\n"
                               f"Beat-Sync ist nicht verfuegbar.{note}")
        self.refresh()

    # -------------------------------------------------------------- media
    def check_media(self):
        if self.media_checking:
            return
        self.media_checking = True
        self.media_info.set("Pruefe Dateien ...")
        folder = BASE_DIR / self.s.download_folder
        folder.mkdir(exist_ok=True)

        def work():
            items = validate_media(scan_media(folder))
            self.ui(lambda: self._media_done(items))

        threading.Thread(target=work, daemon=True).start()

    def _media_done(self, items):
        self.media_checking = False
        self.items = items
        imgs = sum(1 for i in items if i["kind"] == "image")
        self.media_info.set(f"{imgs} Bild(er) und {len(items) - imgs} Video(s) nutzbar.")
        if not self.previews_busy and not self.preview_frames:
            self.build_previews()
        self.refresh()

    def choose_media_folder(self):
        d = filedialog.askdirectory(initialdir=str(BASE_DIR), title="Ordner mit Bildern/Videos")
        if d:
            try:
                self.s.download_folder = os.path.relpath(d, BASE_DIR) if \
                    Path(d).resolve().is_relative_to(BASE_DIR) else d
            except Exception:
                self.s.download_folder = d
            self.check_media()
            messagebox.showinfo("Ordner", f"Medienordner:\n{d}\n\nGilt ab jetzt (Tab-Anzeige nach Neustart).")

    def start_downloader(self):
        folder = BASE_DIR / self.s.download_folder
        folder.mkdir(exist_ok=True)
        code = f"from downloader import run_downloader; run_downloader({str(folder)!r})"
        flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
        try:
            subprocess.Popen([sys.executable, "-c", code], cwd=str(BASE_DIR), creationflags=flags)
            self.status_var.set("Downloader laeuft in einem eigenen Fenster. Danach 'Neu pruefen'.")
        except Exception as e:
            messagebox.showerror("Downloader", str(e))

    # ------------------------------------------------------------ settings
    def apply_to_settings(self):
        s = self.s
        key = self.speed_key()
        s.speed = key
        s.beat_every = BEAT_OPTIONS.get(self.beat_var.get(), 2)
        lo = max(0.03, round(float(self.min_var.get()), 2))
        s.min_duration = lo
        s.max_duration = max(lo, round(float(self.max_var.get()), 2))
        full = self.full_var.get() and self.song_path and self.song_len
        s.target_duration = float(self.cap_seconds() if full else round(self.len_var.get()))
        s.repeat_media = bool(self.repeat_var.get())
        s.effects = {k: bool(v.get()) for k, v in self.fx_vars.items()}
        if not s.effects.get("zoom"):
            s.effects["saturation"] = False
        texts = [t.strip().upper() for t in self.text_var.get().split(",") if t.strip()]
        if texts:
            s.overlay_texts = texts
        r = self.res_options.get(self.res_var.get())
        s.resolution = list(r) if r else None
        s.base_fps = int(self.fps_var.get())
        s.effect_preset = "" if self.preset_var.get() == CUSTOM_PRESET else self.preset_var.get()
        s.video_clip_min, s.video_clip_max = self.clip_options.get(self.clip_var.get(), (2.0, 4.0))
        s.progression_mode = self.prog_mode_key()
        s.progression_source = self.prog_src_key()
        s.custom_phase_words = [v.get() for v in self.custom_vars]
        s.pause_seconds = float(self.pause_var.get())
        s.min_phase_seconds = float(self.minp_var.get())
        s.metronome_sync = bool(self.sync_var.get())
        s.gif_beats_per_loop = GIF_LOOP_OPTIONS.get(self.gif_loop_var.get(), 2.0)
        s.text_every_beats = TEXT_BEAT_OPTIONS.get(self.text_beat_var.get(), 2)
        s.beat_strength = round(float(self.bstrength_var.get()), 2)
        s.render_workers = WORKER_OPTIONS.get(self.workers_var.get(), 0)
        s.notify_done = bool(self.notify_var.get())

    def save_all(self):
        try:
            self.apply_to_settings()
            save_settings(self.s, SETTINGS_FILE)
            GUI_STATE_FILE.write_text(json.dumps({"song": self.song_var.get()}), encoding="utf-8")
        except Exception:
            pass

    def on_close(self):
        if self.busy and not messagebox.askyesno("Beenden", "Es wird gerade gerendert. Abbrechen und beenden?"):
            return
        self.cancel.set()
        self.save_all()
        self.destroy()

    # -------------------------------------------------------------- render
    def set_busy(self, busy):
        self.busy = busy
        st = "disabled" if busy else "normal"
        self.btn_prev.configure(state=st)
        self.btn_render.configure(state=st)
        self.btn_cancel.configure(state="normal" if busy else "disabled")
        if self.btn_live is not None:
            self.btn_live.configure(state=st)

    def pick_filename(self, out_dir):
        name = "".join(c for c in self.name_var.get() if c not in '\\/:*?"<>|').strip().rstrip(".")
        if name:
            if name.lower().endswith(".mp4"):
                name = name[:-4]
            fn = f"{name}.mp4"
            if (out_dir / fn).exists() and not messagebox.askyesno(
                    "Datei existiert", f"{fn} gibt es schon. Ueberschreiben?"):
                return None
            return fn
        highest = 0
        for f in out_dir.glob("goon_cumpilation_*.mp4"):
            try:
                highest = max(highest, int(f.stem.split("_")[-1]))
            except ValueError:
                pass
        self.s.auto_counter = max(highest, self.s.auto_counter) + 1
        return f"goon_cumpilation_{self.s.auto_counter:04d}.mp4"

    def on_progress(self, label, cur, total):
        frac = min(1.0, cur / max(1, total))
        self.bar.set(frac)
        now = time.time()
        el = now - self._t0
        self._samples.append((now, frac))
        self._samples = [x for x in self._samples if now - x[0] <= 20.0]   # speed of the last 20 s
        eta = ""
        if frac > 0.02 and len(self._samples) >= 2:
            (t0, f0), (t1, f1) = self._samples[0], self._samples[-1]
            if f1 > f0 and t1 > t0:
                eta = f", noch ca. {fmt_mmss((1.0 - frac) * (t1 - t0) / (f1 - f0))} min"
        self.status_var.set(f"{label}: {frac * 100:.0f} %  (vergangen {fmt_mmss(el)} min{eta})")
        self.title(f"{frac * 100:.0f} %  -  Goon Cumpilation Generator")

    def notify_done(self):
        """Sound + window to the front when a long render is finished."""
        try:
            import winsound
            winsound.MessageBeep(winsound.MB_ICONASTERISK)
        except Exception:
            try:
                self.bell()
            except Exception:
                pass
        try:
            self.deiconify()
            self.lift()
            self.attributes("-topmost", True)
            self.after(800, lambda: self.attributes("-topmost", False))
            self.focus_force()
        except Exception:
            pass

    def start_render(self, preview=False):
        if self.busy:
            return
        if not self.items:
            messagebox.showerror("Keine Medien", "Keine nutzbaren Bilder/Videos gefunden (Tab 'Medien').")
            return
        self.apply_to_settings()
        s = self.s
        if s.speed == "beats" and not (self.timeline and self.timeline.beats):
            messagebox.showerror("Beat-Sync", "Beat-Sync braucht ein Lied mit erfolgreicher Analyse.")
            return
        out_dir = self._out_dir()
        items, song, timeline = list(self.items), self.song_path, self.timeline
        if preview:
            w, h = s.resolution or auto_resolution(items)
            rs = replace(s, target_duration=min(15, s.target_duration),
                         resolution=[max(2, w // 4 * 2), max(2, h // 4 * 2)])
            final = tmp = out_dir / "_preview.mp4"
            label = "Vorschau"
        else:
            fn = self.pick_filename(out_dir)
            if not fn:
                return
            rs = s
            final, tmp = out_dir / fn, out_dir / f"_temp_{fn}"
            label = "Rendern"
        save_settings(s, SETTINGS_FILE)
        self.cancel.clear()
        self.set_busy(True)
        self.bar.set(0)
        self._t0 = time.time()
        self._samples = []
        self.tabs.set("Render")
        self.log(f"--- {label} startet ({rs.target_duration:.0f} s, Tempo: {s.speed}) ---")

        def progress(stage, cur, total):
            self.ui(lambda: self.on_progress(label, cur, total))

        def finish(ok, msg, path=None):
            self.ui(lambda: self._render_done(ok, msg, path, preview))

        def work():
            try:
                res = render(rs, items, tmp, BASE_DIR, progress, self.cancel,
                             audio_path=song, timeline=timeline,
                             plan_duration=s.target_duration if preview else None)
            except Exception as e:
                finish(False, f"Unerwarteter Fehler: {e}")
                return
            if res.cancelled:
                self._rm(tmp)
                finish(False, "Abgebrochen - temporaere Datei entfernt.")
                return
            if not res.ok:
                finish(False, res.message)
                return
            note = (res.message + "\n") if res.message else ""
            note += f"Encoder: {res.encoder}"
            if res.encoder == "mp4v":
                note += " (FFmpeg nicht gefunden - langsamer, groessere Datei)"
            self.ui(lambda: self.log(note))
            if preview:
                shown = tmp
                if song and not res.has_audio:
                    ok, msg = mux_audio(tmp, song, out_dir / "_preview_audio.mp4", rs.target_duration)
                    if ok:
                        shown = out_dir / "_preview_audio.mp4"
                finish(True, "Vorschau fertig.", shown)
                return
            if song and not res.has_audio:
                self.ui(lambda: self.status_var.set("Fuege Ton hinzu ..."))
                ok, msg = mux_audio(tmp, song, final, s.target_duration)
                if not ok:
                    finish(False, f"Ton konnte nicht hinzugefuegt werden: {msg}\nStummes Video: {tmp}")
                    return
                self._rm(tmp)
            else:
                os.replace(tmp, final)
            finish(True, "Fertig!", final)

        threading.Thread(target=work, daemon=True).start()

    @staticmethod
    def _rm(p):
        try:
            os.remove(p)
        except OSError:
            pass

    def _render_done(self, ok, msg, path, preview):
        self.set_busy(False)
        self.title("Goon Cumpilation Generator")
        self.status_var.set(msg.splitlines()[0] if msg else "")
        self.log(msg)
        if ok and not preview and self.s.notify_done:
            self.notify_done()
        if ok:
            self.bar.set(1)
            self.log(f"Datei: {path}")
            if preview:
                open_path(path)
                self.log("(Das volle Video nutzt neue Zufallsschnitte und sieht im Detail anders aus.)")
            else:
                reveal_file(path)
                self.log("Denk dran: Wasser trinken, Pausen machen :)")
        elif "Abgebrochen" not in msg:
            messagebox.showerror("Fehler", msg)
        self.save_all()

    # -------------------------------------------------------------- wizard
    # -------------------------------------------------------------- live preview
    def build_live_tab(self, parent):
        self._section_title(parent, "Live-Vorschau (direkt hier im Fenster, ohne Ton)")
        ctk.CTkLabel(parent, text="Rechnet ein paar Sekunden klein vor und spielt sie hier in Schleife ab. "
                     "Mit dem Schieber springst du an eine Stelle des Liedes, z. B. zu einem Drop oder "
                     "in eine andere Phase.", anchor="w", justify="left", wraplength=700,
                     text_color="gray").pack(fill="x")
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=6)
        self.live_slider = ctk.CTkSlider(row, from_=0, to=100, number_of_steps=100,
                                         variable=self.live_start_var, width=380,
                                         command=lambda v: self.live_start_txt.set(
                                             f"Start bei {fmt_mmss(float(v))}"))
        self.live_slider.pack(side="left")
        ctk.CTkLabel(row, textvariable=self.live_start_txt, width=120).pack(side="left", padx=8)
        ctk.CTkOptionMenu(row, values=list(LIVE_LEN_OPTIONS), variable=self.live_len_var,
                          width=120).pack(side="left")
        row2 = ctk.CTkFrame(parent, fg_color="transparent")
        row2.pack(fill="x", pady=4)
        self.btn_live = ctk.CTkButton(row2, text="Vorschau erzeugen und abspielen", width=250,
                                      command=self.start_live)
        self.btn_live.pack(side="left")
        ctk.CTkButton(row2, text="Stopp", width=80, fg_color="gray35", hover_color="gray25",
                      command=self.stop_live).pack(side="left", padx=8)
        ctk.CTkLabel(parent, textvariable=self.live_status, anchor="w", text_color="gray"
                     ).pack(fill="x")
        self.live_label = ctk.CTkLabel(parent, text="", width=216, height=384)
        self.live_label.pack(pady=8)

    def _refresh_live(self):
        cap = max(1.0, float(self.cap_seconds()))
        dur = LIVE_LEN_OPTIONS.get(self.live_len_var.get(), 5)
        hi = max(1.0, cap - dur)
        try:
            self.live_slider.configure(from_=0, to=hi, number_of_steps=max(1, int(hi)))
            if self.live_start_var.get() > hi:
                self.live_start_var.set(hi)
            self.live_start_txt.set(f"Start bei {fmt_mmss(self.live_start_var.get())}")
        except Exception:
            pass

    def stop_live(self):
        self.live_token += 1

    def start_live(self):
        if self.busy:
            return
        if not self.items:
            messagebox.showerror("Keine Medien", "Keine nutzbaren Bilder/Videos gefunden (Tab 'Medien').")
            return
        self.apply_to_settings()
        s = self.s
        tl = self.timeline
        if s.speed == "beats" and not (tl and tl.beats):
            messagebox.showerror("Beat-Sync", "Beat-Sync braucht ein Lied mit erfolgreicher Analyse.")
            return
        self.stop_live()
        dur = LIVE_LEN_OPTIONS.get(self.live_len_var.get(), 5)
        full = float(s.target_duration)
        t0 = float(self.live_start_var.get()) if self.song_path else 0.0
        t0 = max(0.0, min(t0, max(0.0, full - dur)))
        w, h = s.resolution or auto_resolution(self.items)
        rw = 216
        rh = max(2, int(round(h / max(1, w) * rw)) // 2 * 2)
        rs = replace(s, target_duration=float(dur), resolution=[rw, rh], base_fps=24,
                     render_workers=1)
        tl_shift = None
        if tl is not None:
            tl_shift = Timeline(duration=float(dur), bpm=tl.bpm,
                                beats=[b - t0 for b in tl.beats if b >= t0],
                                drops=[d - t0 for d in tl.drops if d >= t0])
        items = list(self.items)
        sink = ListSink()
        self.cancel.clear()
        self.set_busy(True)
        self.live_status.set("Rechne Vorschau ...")

        def work():
            try:
                res = render(rs, items, None, BASE_DIR, None, self.cancel, timeline=tl_shift,
                             plan_duration=full, sink=sink, plan_timeline=tl, stage_offset=t0)
                if res.cancelled or not res.ok or not sink.frames:
                    msg = res.message or "Keine Bilder erzeugt."
                    self.ui(lambda: self._live_done(None, msg, rs.base_fps))
                    return
                pils = [Image.fromarray(cv2.cvtColor(f, cv2.COLOR_BGR2RGB)) for f in sink.frames]
                self.ui(lambda: self._live_done(pils, "", rs.base_fps))
            except Exception as e:
                msg = f"Fehler: {e}"
                self.ui(lambda: self._live_done(None, msg, rs.base_fps))

        threading.Thread(target=work, daemon=True).start()

    def _live_done(self, pils, msg, fps):
        self.set_busy(False)
        if not pils:
            self.live_status.set(msg or "Abgebrochen.")
            return
        self.live_pils = pils
        self.live_status.set(f"Spielt in Schleife ({len(pils)} Bilder). Das volle Video hat andere "
                             "Zufallsschnitte und Ton.")
        self.live_token += 1
        self._live_tick(self.live_token, 0, int(1000 / max(1, fps)))

    def _live_tick(self, token, i, delay):
        if token != self.live_token or not self.live_pils:
            return
        pil = self.live_pils[i % len(self.live_pils)]
        h = int(216 * pil.height / max(1, pil.width))
        self.live_img = ctk.CTkImage(pil, size=(216, h))
        self.live_label.configure(image=self.live_img)
        self.after(delay, lambda: self._live_tick(token, i + 1, delay))

    # -------------------------------------------------------------- projects
    def _project_dir(self):
        d = BASE_DIR / PROJECT_DIR_NAME
        d.mkdir(exist_ok=True)
        return d

    def save_project(self):
        self.apply_to_settings()
        path = filedialog.asksaveasfilename(
            title="Projekt speichern", initialdir=str(self._project_dir()), defaultextension=".gcgproj",
            filetypes=[("GCG-Projekt", "*.gcgproj")])
        if not path:
            return
        song = self.song_var.get()
        data = {"gcg_project": 1, "song": "" if song == NO_SONG else song,
                "full_length": bool(self.full_var.get()), "settings": asdict(self.s)}
        try:
            Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
            self.status_var.set(f"Projekt gespeichert: {Path(path).name}")
        except OSError as e:
            messagebox.showerror("Projekt", f"Konnte nicht speichern: {e}")

    def load_project(self):
        path = filedialog.askopenfilename(
            title="Projekt laden", initialdir=str(self._project_dir()),
            filetypes=[("GCG-Projekt", "*.gcgproj"), ("Alle Dateien", "*.*")])
        if not path:
            return
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            if "gcg_project" not in data:
                raise ValueError("Das ist keine GCG-Projektdatei.")
        except Exception as e:
            messagebox.showerror("Projekt", f"Konnte nicht laden: {e}")
            return
        s = settings_from_dict(data.get("settings"))
        self.s = s
        self.apply_settings_to_vars(s, data.get("full_length", True))
        song = data.get("song") or NO_SONG
        self.refresh_songs()
        notes = []
        if song != NO_SONG and song not in self.songs:
            notes.append(f"Das Lied '{song}' fehlt im Ordner 'audio files'.")
            song = NO_SONG
        self.song_var.set(song)
        self.check_media()
        self.status_var.set(f"Projekt geladen: {Path(path).name}" + ("  " + " ".join(notes) if notes else ""))
        if notes:
            messagebox.showinfo("Projekt", " ".join(notes))

    def apply_settings_to_vars(self, s, full_length=True):
        """Pushes a Settings object into all widgets (mirror of _init_vars)."""
        key = s.speed if s.speed in self.speed_labels else "fast"
        self.speed_var.set(self.speed_labels[key])
        inv = {v: k for k, v in BEAT_OPTIONS.items()}
        self.beat_var.set(inv.get(s.beat_every, "Jeder 2. Beat"))
        self.min_var.set(float(s.min_duration))
        self.max_var.set(float(s.max_duration))
        self.full_var.set(bool(full_length))
        self.len_var.set(float(s.target_duration))
        self.repeat_var.set(bool(s.repeat_media))
        for k, v in self.fx_vars.items():
            v.set(bool(s.effects.get(k, False)))
        self.text_var.set(", ".join(s.overlay_texts))
        cur_clip = (float(s.video_clip_min), float(s.video_clip_max))
        if cur_clip not in self.clip_options.values():
            self.clip_options[f"{de(cur_clip[0])} bis {de(cur_clip[1])} Sekunden (Projekt)"] = cur_clip
        self.clip_var.set(next(k for k, v in self.clip_options.items() if v == cur_clip))
        self.preset_var.set(s.effect_preset if s.effect_preset in self.preset_values else CUSTOM_PRESET)
        self.refresh_prog_sources()
        self.prog_mode_var.set(PROG_MODES.get(s.progression_mode, PROG_MODES["off"]))
        self.prog_src_var.set(next((k for k, v in self.prog_src_labels.items()
                                    if v == s.progression_source), "Preset: normal_preset"))
        self.pause_var.set(str(int(s.pause_seconds)) if str(int(s.pause_seconds)) in PAUSE_OPTIONS else "4")
        self.minp_var.set(str(int(s.min_phase_seconds)) if str(int(s.min_phase_seconds)) in MINPHASE_OPTIONS else "8")
        words = list(s.custom_phase_words) + [""] * 8
        for i, v in enumerate(self.custom_vars):
            v.set(words[i])
        cur = s.resolution
        if cur and list(cur) not in self.res_options.values():
            self.res_options[f"{cur[0]} x {cur[1]} (Projekt)"] = list(cur)
        self.res_var.set(next((k for k, v in self.res_options.items()
                               if v == (list(cur) if cur else None)), "Automatisch (aus den Bildern)"))
        self.fps_var.set(str(s.base_fps) if str(s.base_fps) in FPS_OPTIONS else "30")
        self.sync_var.set(bool(s.metronome_sync))
        inv_t = {v: k for k, v in TEXT_BEAT_OPTIONS.items()}
        self.text_beat_var.set(inv_t.get(int(s.text_every_beats), "Alle 2 Beats"))
        inv_g = {v: k for k, v in GIF_LOOP_OPTIONS.items()}
        self.gif_loop_var.set(inv_g.get(float(s.gif_beats_per_loop), "2 Beats"))
        self.bstrength_var.set(float(s.beat_strength))
        inv_w = {v: k for k, v in WORKER_OPTIONS.items()}
        self.workers_var.set(inv_w.get(int(s.render_workers), "Automatisch (empfohlen)"))
        self.notify_var.set(bool(s.notify_done))
        self.refresh()

    def open_help(self, tab=None):
        if self.help_win is not None:
            try:
                if self.help_win.winfo_exists():
                    self.help_win.focus()
                    return
            except Exception:
                pass
        self.help_win = HelpWindow(self)

    def run_ffmpeg_check(self):
        """FFmpeg check in the background; result goes to the log and the help window."""
        def work():
            info = check_ffmpeg()
            self.ffmpeg_info = info
            self.ui(lambda: self.log(("FFmpeg: " if info["ok"] else "ACHTUNG - ") + info["message"]))
            if not info["ok"]:
                self.ui(lambda: self.status_var.set("FFmpeg fehlt oder ist unvollständig (siehe Hilfe > System)."))
        threading.Thread(target=work, daemon=True).start()

    def open_wizard(self):
        if self.wizard is not None:
            try:
                if self.wizard.winfo_exists():
                    self.wizard.focus()
                    return
            except Exception:
                pass
        self.wizard = Wizard(self)

    def summary(self):
        self.apply_to_settings()
        s = self.s
        fx = [EFFECT_DE[k] for k, v in s.effects.items() if v]
        tempo = self.speed_var.get()
        return (f"Lied: {self.song_var.get()}\n"
                f"Medien: {self.media_info.get()}\n"
                f"Tempo: {tempo}\n"
                f"Laenge: {int(s.target_duration)} s\n"
                f"Effekte: {', '.join(fx) if fx else 'keine'}\n"
                f"Progression: {PROG_MODES.get(s.progression_mode)}")


class Wizard(ctk.CTkToplevel):
    """Schritt-fuer-Schritt: nutzt dieselben Variablen wie die Tabs."""

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("Assistent")
        app._set_icon(self)
        self.geometry("780x740")
        self.transient(app)
        self.step = 0
        self.steps = [
            ("1. Lied", "Waehle das Lied, zu dem das Video laufen soll. Das Programm erkennt "
                        "Tempo (BPM) und Drops automatisch.", app.build_song_section),
            ("2. Medien", "Hier siehst du, wie viele Bilder/Videos nutzbar sind. Mit dem "
                          "Downloader kannst du neue holen.", app.build_media_section),
            ("3. Tempo", "Wie schnell sollen die Bilder wechseln? Bei Beat-Sync schneidet das "
                         "Programm im Takt des Liedes.", app.build_speed_section),
            ("4. Laenge", "Standard: so lang wie das Lied. Du kannst es auch kuerzer machen.",
             app.build_length_section),
            ("5. Takt", "Metronom, Text und Beat-Effekte im Rhythmus des Liedes.",
             app.build_rhythm_section),
            ("6. Effekte", "Waehle ein Preset (z. B. Love) oder schalte Effekte einzeln ein und aus. "
                           "Die Vorschau zeigt, was jeder Effekt macht.", app.build_effects_scroll),
            ("7. Progression", "Optional: das Video in 8 Phasen steigern, mit Pausen, anderen Woertern "
                               "und schnellerem Metronom.", app.build_progression_scroll),
            ("8. Fertig", "Zusammenfassung. Am besten erst eine kurze Vorschau erstellen.",
             self.build_finish),
        ]
        self.head = ctk.CTkLabel(self, font=ctk.CTkFont(size=18, weight="bold"), anchor="w")
        self.head.pack(fill="x", padx=16, pady=(14, 2))
        self.expl = ctk.CTkLabel(self, anchor="w", justify="left", wraplength=570, text_color="gray")
        self.expl.pack(fill="x", padx=16)
        self.body = ctk.CTkFrame(self)
        self.body.pack(fill="both", expand=True, padx=16, pady=10)
        nav = ctk.CTkFrame(self, fg_color="transparent")
        nav.pack(fill="x", padx=16, pady=(0, 14))
        self.btn_back = ctk.CTkButton(nav, text="Zurueck", width=100, command=lambda: self.go(-1))
        self.btn_back.pack(side="left")
        self.btn_next = ctk.CTkButton(nav, text="Weiter", width=100, command=lambda: self.go(1))
        self.btn_next.pack(side="right")
        ctk.CTkButton(nav, text="Schliessen", width=100, fg_color="gray30",
                      command=self.destroy).pack(side="right", padx=8)
        self.show()

    def go(self, d):
        self.step = max(0, min(len(self.steps) - 1, self.step + d))
        self.show()

    def show(self):
        for w in self.body.winfo_children():
            w.destroy()
        title, expl, builder = self.steps[self.step]
        self.head.configure(text=f"{title}   (Schritt {self.step + 1} von {len(self.steps)})")
        self.expl.configure(text=expl)
        builder(self.body)
        self.btn_back.configure(state="normal" if self.step > 0 else "disabled")
        self.btn_next.configure(state="normal" if self.step < len(self.steps) - 1 else "disabled")

    def build_finish(self, parent):
        ctk.CTkLabel(parent, text=self.app.summary(), justify="left", anchor="w", wraplength=540
                     ).pack(fill="x", padx=10, pady=10)
        ctk.CTkButton(parent, text="Vorschau erstellen (15 s)", width=220,
                      command=lambda: self.run(True)).pack(pady=6)
        ctk.CTkButton(parent, text="Video rendern", width=220,
                      command=lambda: self.run(False)).pack(pady=6)

    def run(self, preview):
        self.destroy()
        self.app.start_render(preview)


class HelpWindow(ctk.CTkToplevel):
    """Help: one tab per topic (texts live in gcg/helptext.py) plus folder shortcuts and system check."""

    FOLDERS = [("audio files", "audio_folder"), ("content", "download_folder"),
               ("generated goon cumpilations", "output_folder"), ("text presets", "presets_folder"),
               ("effect presets", "effect_presets_folder"), ("overlays", "overlays_folder")]

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("Hilfe")
        self.geometry("760x620")
        app._set_icon(self)
        tabs = ctk.CTkTabview(self)
        tabs.pack(fill="both", expand=True, padx=12, pady=10)
        for name, text in HELP.items():
            tabs.add(name)
            box = ctk.CTkTextbox(tabs.tab(name), wrap="word")
            box.pack(fill="both", expand=True)
            box.insert("1.0", text)
            box.configure(state="disabled")
        tabs.add("Ordner öffnen")
        fr = ctk.CTkFrame(tabs.tab("Ordner öffnen"), fg_color="transparent")
        fr.pack(fill="x", pady=6)
        for label, attr in self.FOLDERS:
            ctk.CTkButton(fr, text=label, width=300, anchor="w",
                          command=lambda a=attr: self.open_folder(a)).pack(anchor="w", pady=3)
        tabs.add("System")
        self.sys_box = ctk.CTkTextbox(tabs.tab("System"), wrap="word")
        self.sys_box.pack(fill="both", expand=True)
        self.fill_system()

    def open_folder(self, attr):
        p = BASE_DIR / getattr(self.app.s, attr)
        try:
            p.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        open_path(p)

    def fill_system(self):
        info = self.app.ffmpeg_info
        n = os.cpu_count() or 1
        lines = [f"Programmordner: {BASE_DIR}", f"CPU-Kerne: {n}", ""]
        if info is None:
            lines.append("FFmpeg: wird noch geprüft ... Fenster kurz schließen und wieder öffnen.")
        else:
            lines.append("FFmpeg: " + info["message"])
            if info["path"]:
                lines.append(f"Pfad: {info['path']}")
            if info["version"]:
                lines.append(info["version"])
        self.sys_box.insert("1.0", "\n".join(lines))
        self.sys_box.configure(state="disabled")


if __name__ == "__main__":
    try:                                    # own taskbar entry with our icon on Windows
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("gcg.generator.v2")
    except Exception:
        pass
    App().mainloop()
