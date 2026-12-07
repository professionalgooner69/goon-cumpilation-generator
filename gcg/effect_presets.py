"""Effect presets: named sets of effect switches (+ optional strength settings),
stored as small JSON files in the folder "effect presets"."""
from __future__ import annotations

import json
import re
from pathlib import Path

from .settings import EFFECT_NAMES, AUTO_EFFECTS

# strength settings a preset may override (name -> type)
SETTING_KEYS = {
    "zoom_transition_frames": int, "parallax_intensity": int, "shake_intensity": int,
    "glitch_intensity": int, "strobe_duration": float, "vignette_strength": float,
    "chromatic_shift": int, "scanline_intensity": float, "text_font_scale": float,
    "beat_strength": float,
}


BUILTIN_VERSION = 3


def _on(*names):
    return {k: (k in names) for k in EFFECT_NAMES}


BUILTIN = {
    "auto": {
        "description": "All main effects, balanced.",
        "description_de": "Alle Haupteffekte, ausgewogen.",
        "effects": dict(AUTO_EFFECTS), "settings": {}},
    "love": {
        "description": "Soft, pink and dreamy: crossfades, zoom/whip blur, photo wall, glow-like vignette.",
        "description_de": "Weich und verträumt: Überblendungen, Zoom-/Wisch-Blur, Kachelwand, sanfte Vignette.",
        "effects": _on("zoom", "ghost", "zoomblur", "whip", "flash", "tiles", "saturation",
                       "parallax", "pulse", "colorwindow", "vignette", "glow", "beatpulse", "ov_sparkles",
                       "ov_neon_hearts", "ov_drip_hearts", "ov_splat", "ov_plasma"),
        "settings": {"vignette_strength": 0.35, "zoom_transition_frames": 5,
                     "parallax_intensity": 25}},
    "chaos": {
        "description": "Everything on. Very intense (strobe warning!).",
        "description_de": "Alles an. Sehr intensiv (Strobe-Warnung!).",
        "effects": {k: (k not in ("png", "ov_files")) for k in EFFECT_NAMES}, "settings": {}},
    "clean": {
        "description": "Calm: zoom and crossfade plus text, no distortion.",
        "description_de": "Ruhig: Zoom und Überblendung plus Text, keine Verzerrung.",
        "effects": _on("zoom", "ghost", "text", "vignette"), "settings": {}},
    "glitchcore": {
        "description": "Harsh digital look: glitch, RGB split, scanlines, whip blur, shake.",
        "description_de": "Hart und digital: Glitch, RGB-Versatz, Scanlines, Wisch-Blur, Wackeln.",
        "effects": _on("whip", "zoomblur", "flash", "glitch", "chromatic", "scanlines", "shake",
                       "strobe", "pulse", "punch", "beatsplit", "ov_shapes", "text"),
        "settings": {"glitch_intensity": 25, "chromatic_shift": 5}},
}


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9_-]+", "_", name.strip().lower()).strip("_") or "preset"


def ensure_builtin(folder) -> None:
    folder = Path(folder)
    try:
        folder.mkdir(parents=True, exist_ok=True)
        for name, d in BUILTIN.items():
            p = folder / f"{name}.json"
            old = -1
            if p.exists():
                try:
                    old = int(json.loads(p.read_text(encoding="utf-8")).get("version", 0))
                except Exception:
                    old = 0
            if old < BUILTIN_VERSION:        # new or outdated built-in preset (own presets use other names)
                p.write_text(json.dumps(dict(d, version=BUILTIN_VERSION), indent=2, ensure_ascii=False),
                             encoding="utf-8")
    except OSError:
        pass


def list_presets(folder) -> list:
    """Preset names; built-in ones first (files are created if missing)."""
    ensure_builtin(folder)
    try:
        found = sorted(p.stem for p in Path(folder).glob("*.json"))
    except OSError:
        found = list(BUILTIN)
    return [n for n in BUILTIN if n in found] + [n for n in found if n not in BUILTIN]


def load_preset(folder, name):
    """-> (effects {all names: bool}, settings {...}, description, description_de, warnings)."""
    warns = []
    d = None
    if name in BUILTIN and not (Path(folder) / f"{name}.json").exists():
        ensure_builtin(folder)
    try:
        d = json.loads((Path(folder) / f"{name}.json").read_text(encoding="utf-8"))
        if not isinstance(d, dict):
            raise ValueError("not a JSON object")
    except Exception as e:
        warns.append(f"Preset '{name}' unreadable ({e}) - using the auto preset.")
        d = BUILTIN["auto"]
    eff = {k: False for k in EFFECT_NAMES}
    for k, v in (d.get("effects") or {}).items():
        if k in eff:
            eff[k] = bool(v)
        else:
            warns.append(f"{name}: unknown effect '{k}' ignored.")
    if not eff.get("zoom"):
        eff["saturation"] = False
    sett = {}
    for k, v in (d.get("settings") or {}).items():
        if k in SETTING_KEYS:
            try:
                sett[k] = SETTING_KEYS[k](v)
            except (TypeError, ValueError):
                warns.append(f"{name}: bad value for '{k}' ignored.")
    desc = str(d.get("description", ""))
    return eff, sett, desc, str(d.get("description_de", desc)), warns


def apply_preset(s, folder, name):
    """Write a preset into Settings `s`. Returns (description_de, warnings)."""
    eff, sett, _, de, warns = load_preset(folder, name)
    s.effects = eff
    for k, v in sett.items():
        setattr(s, k, v)
    s.effect_preset = name
    return de, warns


def save_preset(folder, name, effects: dict, settings: dict | None = None, description="") -> str:
    slug = _slug(name)
    Path(folder).mkdir(parents=True, exist_ok=True)
    d = {"description": description or "Own preset.", "description_de": description or "Eigenes Preset.",
         "effects": {k: bool(effects.get(k, False)) for k in EFFECT_NAMES},
         "settings": settings or {}}
    (Path(folder) / f"{slug}.json").write_text(json.dumps(d, indent=2, ensure_ascii=False),
                                               encoding="utf-8")
    return slug
