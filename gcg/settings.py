"""All settings live in ONE object. No globals, no input() - UI-agnostic."""
from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict, fields
from pathlib import Path
from typing import Optional

# ---------------------------------------------------------------------
# Speed presets: how long each picture/clip is shown (seconds).
# The (min, max) range is picked randomly per cut. Description is shown
# to the user by the CLI / UI.
# ---------------------------------------------------------------------
SPEED_PRESETS = {
    "very_slow": {"label": "Very slow", "min": 1.5, "max": 3.0,
                  "desc": "1.5-3 s per image. Calm, lots of time to look."},
    "slow":      {"label": "Slow",      "min": 0.8, "max": 1.5,
                  "desc": "0.8-1.5 s per image. Relaxed pace."},
    "medium":    {"label": "Medium",    "min": 0.4, "max": 0.8,
                  "desc": "0.4-0.8 s per image. Steady, easy to follow."},
    "fast":      {"label": "Fast",      "min": 0.2, "max": 0.4,
                  "desc": "0.2-0.4 s per image. Quick cuts."},
    "very_fast": {"label": "Very fast", "min": 0.1, "max": 0.2,
                  "desc": "0.1-0.2 s per image. Chaotic flicker (strobe-like!)."},
}
DEFAULT_SPEED = "fast"

# Effects grouped for the UI (order = order in the gallery)
EFFECT_GROUPS = [
    ("Übergänge", ["zoom", "ghost", "zoomblur", "whip", "flash", "tiles"]),
    ("Bild und Bewegung", ["saturation", "parallax", "shake", "glitch", "strobe", "pulse", "colorwindow"]),
    ("Takt (braucht ein Lied)", ["punch", "beatpulse", "beatsplit"]),
    ("Look", ["vignette", "chromatic", "scanlines", "glow"]),
    ("Text und Overlays", ["text", "png", "gif", "ov_sparkles", "ov_neon_hearts", "ov_drip_hearts",
                           "ov_splat", "ov_plasma", "ov_shapes", "ov_files"]),
]
EFFECT_NAMES = [k for _, names in EFFECT_GROUPS for k in names]

EFFECT_LABEL_EN = {
    "zoom": "Zoom transitions", "ghost": "Ghost crossfade (double exposure)",
    "zoomblur": "Zoom-blur transitions", "whip": "Whip-pan blur transitions",
    "flash": "White flash with vertical blur", "tiles": "Photo-wall transitions (rare)",
    "saturation": "Color boost on zoom", "parallax": "Parallax pan", "shake": "Shake",
    "glitch": "Glitch (RGB shift)", "strobe": "Strobe flash on cuts",
    "pulse": "Exposure pulse on every cut", "colorwindow": "B/W picture with colour window",
    "vignette": "Vignette", "chromatic": "Chromatic aberration", "scanlines": "Scanlines",
    "glow": "Soft pink glow", "punch": "Beat punch (zoom on every beat)",
    "beatpulse": "Light pulse on every beat", "beatsplit": "RGB split on every beat", "text": "Text overlays", "png": "PNG overlays",
    "gif": "Metronome GIF in the corner", "ov_sparkles": "Overlay: sparkles",
    "ov_neon_hearts": "Overlay: neon hearts", "ov_drip_hearts": "Overlay: dripping hearts",
    "ov_splat": "Overlay: paint splats", "ov_plasma": "Overlay: purple plasma lightning",
    "ov_shapes": "Overlay: crazy neon shapes", "ov_files": "Overlay: your own GIF/video files",
}
EFFECT_LABEL_DE = {
    "zoom": "Zoom-Übergang", "ghost": "Geister-Überblendung (Doppelbelichtung)",
    "zoomblur": "Zoom-Blur-Übergang", "whip": "Wisch-Blur-Übergang",
    "flash": "Weißer Blitz mit senkrechtem Blur", "tiles": "Kachelwand-Übergang (selten)",
    "saturation": "Farbboost beim Zoom", "parallax": "Parallax-Bewegung", "shake": "Wackeln",
    "glitch": "Glitch (RGB-Versatz)", "strobe": "Strobe-Blitz bei Schnitten",
    "pulse": "Belichtungs-Puls bei jedem Schnitt", "colorwindow": "S/W-Bild mit Farbfenster",
    "vignette": "Vignette", "chromatic": "Chromatische Aberration", "scanlines": "Scanlines",
    "glow": "Weiches rosa Leuchten", "punch": "Beat-Punch (Zoom auf jedem Beat)",
    "beatpulse": "Lichtpuls auf jedem Beat", "beatsplit": "RGB-Versatz auf jedem Beat", "text": "Text-Einblendungen", "png": "PNG-Overlays",
    "gif": "Metronom-GIF in der Ecke", "ov_sparkles": "Overlay: Funken",
    "ov_neon_hearts": "Overlay: Neon-Herzen", "ov_drip_hearts": "Overlay: tropfende Herzen",
    "ov_splat": "Overlay: Farbspritzer", "ov_plasma": "Overlay: lila Plasma-Blitze",
    "ov_shapes": "Overlay: verrückte Neon-Formen", "ov_files": "Overlay: eigene GIF-/Video-Dateien",
}

AUTO_EFFECTS = {k: False for k in EFFECT_NAMES}
AUTO_EFFECTS.update({k: True for k in ("zoom", "ghost", "zoomblur", "whip", "flash", "saturation",
                                       "shake", "text", "gif", "glitch", "strobe", "vignette",
                                       "chromatic", "scanlines")})

MAX_VIDEO_SECONDS = 600


@dataclass
class Settings:
    # folders (all relative to the v2 folder)
    download_folder: str = "content"
    audio_folder: str = "audio files"
    output_folder: str = "generated goon cumpilations"
    gif_path: str = "metronome.gif"
    png_paths: list = field(default_factory=list)

    # video
    base_fps: int = 30
    resolution: Optional[list] = None          # [w, h] or None = auto
    speed: str = DEFAULT_SPEED                 # key of SPEED_PRESETS, "custom" or "beats"
    beat_every: int = 1                        # speed == "beats": cut on every n-th beat
    min_duration: float = 0.2                  # used when speed == "custom"
    max_duration: float = 0.4
    target_duration: float = 60.0              # seconds; CLI/UI sets from song
    repeat_media: bool = True                  # loop images until the song ends

    # effects
    effects: dict = field(default_factory=lambda: dict(AUTO_EFFECTS))
    overlay_texts: list = field(
        default_factory=lambda: ["GOON", "OBEY", "SUBMIT", "GIVE IN", "GOOD BOY"])
    gif_speed_multiplier: float = 3.5
    gif_position: str = "top_left"
    gif_scale: float = 0.3
    text_font_scale: float = 2.0
    text_color: list = field(default_factory=lambda: [255, 255, 255])
    text_thickness: int = 3
    zoom_transition_frames: int = 4
    parallax_intensity: int = 40
    shake_intensity: int = 25
    text_fade_frames: int = 8
    glitch_intensity: int = 15
    strobe_duration: float = 0.05
    vignette_strength: float = 0.5
    chromatic_shift: int = 3
    scanline_intensity: float = 0.3

    auto_counter: int = 0

    # video clips: how long a clip from a video file is shown (seconds).
    # video_clip_max = 0 -> clips are as short as a normal cut.
    video_clip_min: float = 2.0
    video_clip_max: float = 4.0

    # progression (8 phases + pauses, see gcg/progression.py)
    progression_mode: str = "off"            # off | words_metronome | words_metronome_effects
    progression_source: str = "normal_preset"  # preset file name (no .txt) or "custom"
    presets_folder: str = "text presets"
    custom_phase_words: list = field(default_factory=lambda: [""] * 8)
    pause_seconds: float = 4.0
    min_phase_seconds: float = 8.0

    # effect presets (see gcg/effect_presets.py)
    effect_presets_folder: str = "effect presets"
    effect_preset: str = ""

    # overlays / look strengths
    overlays_folder: str = "overlays"
    overlay_strength: float = 0.9
    glow_strength: float = 0.45

    # rhythm (needs a song with beat analysis)
    metronome_sync: bool = True              # metronome GIF swings with the BPM
    gif_beats_per_loop: float = 2.0          # one full GIF loop = n beats
    text_every_beats: int = 2                # text changes every n beats (0 = per cut)
    beat_strength: float = 1.0               # strength of punch / pulse / split
    render_workers: int = 0                  # 0 = automatic, 1 = single core
    notify_done: bool = True                 # sound + blinking window when a render is done

    # -- derived ------------------------------------------------------
    def duration_range(self):
        """(min, max) seconds per image for the chosen speed."""
        if self.speed in SPEED_PRESETS:
            p = SPEED_PRESETS[self.speed]
            return p["min"], p["max"]
        lo = max(0.03, float(self.min_duration))
        hi = max(lo, float(self.max_duration))
        return lo, hi


def settings_from_dict(data) -> Settings:
    """Settings from a dict (settings.json or a project file); unknown keys are
    ignored, missing ones use defaults."""
    s = Settings()
    known = {f.name for f in fields(Settings)}
    for k, v in (data or {}).items():
        if k in known and v is not None:
            if k == "effects" and isinstance(v, dict):
                merged = dict(AUTO_EFFECTS)
                merged.update({a: bool(b) for a, b in v.items() if a in merged})
                v = merged
            setattr(s, k, v)
    return s


def load_settings(path: Path) -> Settings:
    """Load settings.json; unknown keys are ignored, missing ones use defaults."""
    path = Path(path)
    if not path.exists():
        return Settings()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"  [!] Could not read {path.name} ({e}) - using defaults.")
        return Settings()
    return settings_from_dict(data)


def save_settings(s: Settings, path: Path) -> None:
    try:
        Path(path).write_text(json.dumps(asdict(s), indent=4, ensure_ascii=False),
                              encoding="utf-8")
    except Exception as e:
        print(f"  [!] Could not save {Path(path).name}: {e}")
