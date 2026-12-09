"""Small preview GIFs for the effect gallery. Built from the user's own
pictures (first two images of the media folder); no UI code here."""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import cv2
import numpy as np

from . import effects as fx
from . import overlays as ov
from .media import imread_unicode
from .settings import EFFECT_NAMES

PREVIEW_W, PREVIEW_H = 108, 192
FRAMES = 14
FRAME_MS = 100
NO_PREVIEW = set()   # every effect gets a demo (png / own files use a sample)
VERSION = 4


def _synthetic(idx, w, h):
    """Fallback picture when the media folder has fewer than 2 images."""
    c1, c2 = [((120, 60, 200), (200, 120, 255)), ((80, 160, 230), (60, 60, 140))][idx % 2]
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    img = (np.array(c1, np.float32) * (1 - t) + np.array(c2, np.float32) * t)
    img = np.repeat(img, w, axis=1).astype(np.uint8)
    cv2.circle(img, (w // 2, h // 2), w // 3, (255, 255, 255), -1)
    cv2.putText(img, "A" if idx % 2 == 0 else "B", (w // 2 - 12, h // 2 + 12),
                cv2.FONT_HERSHEY_SIMPLEX, 1.4, (60, 60, 60), 3, cv2.LINE_AA)
    return img


def load_sources(paths, w=PREVIEW_W, h=PREVIEW_H):
    imgs = []
    for p in list(paths)[:2]:
        im = imread_unicode(p)
        if im is not None:
            imgs.append(fx.resize_with_padding(im, w, h))
    while len(imgs) < 2:
        imgs.append(_synthetic(len(imgs), w, h))
    return imgs


def effect_frames(name, a, b, gif_frames=None, n=FRAMES):
    """BGR frames showing one effect; None if there is nothing to show."""
    h, w = a.shape[:2]
    rng = random.Random(7)
    k = n - 4
    if name in fx.TRANSITIONS:
        tr = [fx.transition_frame(name, a, b, i, k, True, False, False, 5) for i in range(k)]
        return [a, a] + tr + [b, b]
    if name == "saturation":
        tr = [fx.zoom_blend_frame(a, b, i, k, True, True) for i in range(k)]
        return [a, a] + tr + [b, b]
    if name == "parallax":
        return [fx.apply_parallax(a, i, n, max(4, int(40 * w / 1080 * 4)), 1) for i in range(n)]
    if name == "shake":
        random.seed(3)
        return [fx.apply_shake(a, 4) for _ in range(n)]
    if name == "text":
        return [fx.add_text_overlay(a, "GOON", math.sin(math.pi * i / (n - 1)), 0.7,
                                    (255, 255, 255), 1) for i in range(n)]
    if name == "gif":
        if not gif_frames:
            return None
        return [fx.add_gif_overlay(a, gif_frames, i, "top_left") for i in range(n)]
    if name == "glitch":
        random.seed(5)
        return [fx.apply_glitch(a, 6) if i % 3 == 1 else a for i in range(n)]
    if name == "strobe":
        return [fx.apply_strobe(a, 0.85 * max(0.0, 1 - (i % 7) / 4)) for i in range(n)]
    if name == "pulse":
        return [fx.apply_exposure(a, 0.45 * max(0.0, 1 - (i % 7) / 5)) for i in range(n)]
    if name in ("punch", "beatpulse", "beatsplit"):
        out = []
        for i in range(n):
            e = max(0.0, 1.0 - (i % 7) / 5.0)       # a "beat" every 7 ticks
            if name == "punch":
                out.append(fx.apply_punch(a, e * 1.2))
            elif name == "beatpulse":
                out.append(fx.apply_exposure(a, 0.4 * e))
            else:
                out.append(fx.chromatic_shift_fast(a, max(1, int(w * 0.04 * e))) if e > 0 else a)
        return out
    if name == "png":
        heart = np.zeros((int(h * 0.35), int(h * 0.35), 4), np.uint8)
        s_ = heart.shape[0]
        for (cx, cy, r) in ((s_ * 0.33, s_ * 0.38, s_ * 0.2), (s_ * 0.67, s_ * 0.38, s_ * 0.2)):
            cv2.circle(heart, (int(cx), int(cy)), int(r), (200, 80, 255, 255), -1, cv2.LINE_AA)
        cv2.fillPoly(heart, [np.array([[int(s_ * 0.14), int(s_ * 0.5)], [int(s_ * 0.86), int(s_ * 0.5)],
                                       [int(s_ * 0.5), int(s_ * 0.92)]])], (200, 80, 255, 255))
        return [fx.add_png_overlay(a, heart, math.sin(math.pi * i / (n - 1))) for i in range(n)]
    if name == "ov_files":
        o = ov.make_overlay("neon_hearts", w, h, seed=9)
        out = []
        for i in range(n):
            f = ov.blend(a, o.frame(0.4 + i * 0.12), 0.9)
            cv2.putText(f, "DEIN GIF", (6, h - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                        (255, 255, 255), 1, cv2.LINE_AA)
            out.append(f)
        return out
    if name == "colorwindow":
        win = fx.prepare_window(a, random.Random(4))
        return [fx.color_window(a, win, min(1.0, i / 6.0)) for i in range(n)]
    if name.startswith("ov_"):
        o = ov.make_overlay(name[3:], w, h, seed=3)
        return [ov.blend(a, o.frame(0.4 + i * 0.12), 0.9) for i in range(n)]
    on = None
    if name == "glow":
        on = fx.apply_glow(a, 0.6)
    elif name == "vignette":
        mask = fx.build_vignette_mask(h, w, 0.8)
        on = fx.apply_vignette(a, mask)
    elif name == "chromatic":
        on = fx.chromatic_shift_fast(a, max(2, w // 25))
    elif name == "scanlines":
        on = fx.apply_scanlines(a, fx.build_scanline_mask(h, w, 0.5))
    if on is not None:                      # blink: off / on, so the difference is visible
        return [on if (i // 4) % 2 else a for i in range(n)]
    return None


def _key(paths, gif_path):
    def sig(p):
        try:
            st = Path(p).stat()
            return f"{Path(p).name}:{st.st_size}:{int(st.st_mtime)}"
        except OSError:
            return "none"
    return json.dumps([VERSION, [sig(p) for p in list(paths)[:2]], sig(gif_path) if gif_path else ""])


def build_gifs(cache_dir, source_paths, gif_path=None, force=False, names=None) -> dict:
    """Creates cache_dir/<effect>.gif for every effect; returns {name: Path}."""
    from PIL import Image
    cache = Path(cache_dir)
    cache.mkdir(parents=True, exist_ok=True)
    names = [n for n in (names or EFFECT_NAMES) if n not in NO_PREVIEW]
    key = _key(source_paths, gif_path)
    meta = cache / "meta.json"
    files = {n: cache / f"{n}.gif" for n in names}
    if not force and meta.exists() and meta.read_text(encoding="utf-8") == key \
            and all(p.exists() for p in files.values()):
        return files
    a, b = load_sources(source_paths)
    gif_frames = []
    if gif_path and Path(gif_path).exists():
        gif_frames, _ = fx.load_gif_frames(gif_path, int(PREVIEW_W * 0.4), 1.0)
    out = {}
    for n in names:
        frames = effect_frames(n, a, b, gif_frames)
        if not frames:
            continue
        pil = [Image.fromarray(cv2.cvtColor(f, cv2.COLOR_BGR2RGB)) for f in frames]
        pil[0].save(files[n], save_all=True, append_images=pil[1:], duration=FRAME_MS, loop=0)
        out[n] = files[n]
    meta.write_text(key, encoding="utf-8")
    return out


def read_frames(path):
    """PIL RGB frames of a preview GIF, one entry per FRAME_MS tick
    (the GIF writer merges identical frames, so durations are expanded again)."""
    from PIL import Image, ImageSequence
    out = []
    with Image.open(path) as im:
        for fr in ImageSequence.Iterator(im):
            ticks = max(1, round(fr.info.get("duration", FRAME_MS) / FRAME_MS))
            rgb = fr.convert("RGB")
            out.extend([rgb] * ticks)
    return out
