"""Ordnerstruktur: Hauptordner (ROOT) / app / user data.

migrate_legacy() verschiebt Ordner und Dateien der alten Struktur (alles im
Hauptordner) einmalig in "user data". Es wird nie etwas überschrieben.
"""
import shutil
from pathlib import Path

LEGACY_ITEMS = ["audio files", "content", "generated goon cumpilations", "savefiles",
                "text presets", "effect presets", "overlays", "cache",
                "metronome.gif", "gui_state.json"]


def migrate_legacy(root, base):
    root, base = Path(root), Path(base)
    base.mkdir(parents=True, exist_ok=True)
    moved, problems = [], []
    for name in LEGACY_ITEMS:
        src, dst = root / name, base / name
        if not src.exists():
            continue
        if dst.exists():
            if src.is_dir() and dst.is_dir() and not any(dst.iterdir()):
                try:
                    dst.rmdir()
                except OSError:
                    continue
            else:
                continue
        try:
            shutil.move(str(src), str(dst))
            moved.append(name)
        except Exception as e:
            problems.append(f"{name}: {e}")
    return moved, problems
