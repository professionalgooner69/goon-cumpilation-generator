"""Visual effects as pure functions (no globals). Frames are BGR uint8."""
from __future__ import annotations

import random
import cv2
import numpy as np


def add_text_overlay(img, text, alpha, font_scale_base, color, thickness_base):
    overlay = img.copy()
    h, w = img.shape[:2]
    font = cv2.FONT_HERSHEY_SIMPLEX
    impact = 1.0 + 0.35 * (1 - alpha)
    font_scale = font_scale_base * impact
    thickness = max(1, int(thickness_base * impact))
    jx = int((np.random.rand() - 0.5) * 12 * alpha)
    jy = int((np.random.rand() - 0.5) * 8 * alpha)
    (tw, th), _ = cv2.getTextSize(text, font, font_scale, thickness)
    x, y = (w - tw) // 2 + jx, (h + th) // 2 + jy
    if alpha < 0.4:
        glow = np.zeros_like(img)
        for g in (18, 10):
            cv2.putText(glow, text, (x, y), font, font_scale, color,
                        thickness + g, cv2.LINE_AA)
        overlay = cv2.addWeighted(overlay, 1, glow, 0.35 * (1 - alpha), 0)
    for dx, dy in [(-4, 0), (4, 0), (0, -4), (0, 4), (-3, -3), (3, -3), (-3, 3), (3, 3)]:
        cv2.putText(overlay, text, (x + dx, y + dy), font, font_scale,
                    (0, 0, 0), thickness + 2, cv2.LINE_AA)
    for dx, dy in [(0, 0), (1, 0), (0, 1), (1, 1), (2, 0), (0, 2)]:
        cv2.putText(overlay, text, (x + dx, y + dy), font, font_scale,
                    color, thickness, cv2.LINE_AA)
    if alpha > 0.8:
        M = np.float32([[1, 0, np.random.randint(-2, 3)], [0, 1, np.random.randint(-2, 3)]])
        overlay = cv2.warpAffine(overlay, M, (w, h), borderMode=cv2.BORDER_REPLICATE)
    return cv2.addWeighted(img, 1 - alpha, overlay, alpha, 0)


def _blend_bgra(result, overlay_bgra, x, y, alpha):
    """Alpha-blend a BGRA image onto result (in place) at x,y, clipped."""
    h, w = result.shape[:2]
    oh, ow = overlay_bgra.shape[:2]
    y1, y2 = max(0, y), min(h, y + oh)
    x1, x2 = max(0, x), min(w, x + ow)
    if y1 >= y2 or x1 >= x2:
        return
    oy1, ox1 = y1 - y, x1 - x
    oc = overlay_bgra[oy1:oy1 + (y2 - y1), ox1:ox1 + (x2 - x1)]
    a = (oc[:, :, 3:4].astype(np.float32) / 255.0) * alpha
    roi = result[y1:y2, x1:x2].astype(np.float32)
    result[y1:y2, x1:x2] = (roi * (1 - a) + oc[:, :, :3].astype(np.float32) * a).astype(np.uint8)


def add_png_overlay(img, overlay_img, alpha):
    """overlay_img: preloaded BGRA/BGR array (centered)."""
    if overlay_img is None:
        return img
    result = img.copy()
    h, w = img.shape[:2]
    oh, ow = overlay_img.shape[:2]
    if overlay_img.shape[2] == 3:
        overlay_img = cv2.cvtColor(overlay_img, cv2.COLOR_BGR2BGRA)
    _blend_bgra(result, overlay_img, (w - ow) // 2, (h - oh) // 2, alpha)
    return result


def load_gif_frames(gif_path, target_width, speed_multiplier=1.0):
    """Returns (list of BGRA frames, ms per frame after speed-up)."""
    try:
        from PIL import Image
        gif = Image.open(gif_path)
        duration = gif.info.get("duration", 100) or 100
        frames, idx = [], 0
        while True:
            try:
                gif.seek(idx)
            except EOFError:
                break
            arr = cv2.cvtColor(np.array(gif.convert("RGBA")), cv2.COLOR_RGBA2BGRA)
            h, w = arr.shape[:2]
            s = target_width / w
            frames.append(cv2.resize(arr, (max(1, int(w * s)), max(1, int(h * s))),
                                     interpolation=cv2.INTER_AREA))
            idx += 1
        return frames, duration / max(0.01, speed_multiplier)
    except Exception as e:
        print(f"  [!] Could not load GIF: {e}")
        return [], 0


def add_gif_overlay(img, frames, index, position="top_left"):
    if not frames:
        return img
    g = frames[index % len(frames)]
    h, w = img.shape[:2]
    gh, gw = g.shape[:2]
    pos = {"top_left": (20, 20), "top_right": (w - gw - 20, 20),
           "bottom_left": (20, h - gh - 20), "bottom_right": (w - gw - 20, h - gh - 20)}
    x, y = pos.get(position, (20, 20))
    result = img.copy()
    _blend_bgra(result, g, x, y, 1.0)
    return result


def resize_with_padding(img, tw, th):
    h, w = img.shape[:2]
    s = min(tw / w, th / h)
    nw, nh = max(1, int(w * s)), max(1, int(h * s))
    resized = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA)
    canvas = np.zeros((th, tw, 3), dtype=np.uint8)
    y0, x0 = (th - nh) // 2, (tw - nw) // 2
    canvas[y0:y0 + nh, x0:x0 + nw] = resized
    return canvas


def apply_glitch(img, intensity):
    h, w = img.shape[:2]
    chans = list(cv2.split(img))
    for i in range(3):
        M = np.float32([[1, 0, random.randint(-intensity, intensity)], [0, 1, 0]])
        chans[i] = cv2.warpAffine(chans[i], M, (w, h), borderMode=cv2.BORDER_REPLICATE)
    return cv2.merge(chans)


def apply_strobe(img, intensity=0.8):
    return cv2.addWeighted(img, 1 - intensity, np.full_like(img, 255), intensity, 0)


def build_vignette_mask(h, w, strength):
    y, x = np.ogrid[:h, :w]
    dist = np.sqrt((x - w / 2) ** 2 + (y - h / 2) ** 2)
    m = np.clip(1 - (dist / np.sqrt((w / 2) ** 2 + (h / 2) ** 2)) * strength, 0, 1)
    return m.astype(np.float32)[:, :, None]


def apply_vignette(img, mask):
    return (img * mask).astype(np.uint8)


def build_chromatic_matrices(shift):
    return (np.float32([[1, 0, shift], [0, 1, 0]]),
            np.float32([[1, 0, -shift], [0, 1, 0]]))


def apply_chromatic(img, mats):
    h, w = img.shape[:2]
    b, g, r = cv2.split(img)
    r = cv2.warpAffine(r, mats[0], (w, h), borderMode=cv2.BORDER_REPLICATE)
    b = cv2.warpAffine(b, mats[1], (w, h), borderMode=cv2.BORDER_REPLICATE)
    return cv2.merge([b, g, r])


def build_scanline_mask(h, w, intensity):
    m = np.ones((h, 1, 1), dtype=np.float32)
    m[::2] = 1.0 - intensity
    return m


def apply_scanlines(img, mask):
    return (img * mask).astype(np.uint8)


def apply_shake(img, intensity):
    h, w = img.shape[:2]
    M = np.float32([[1, 0, random.randint(-intensity, intensity)],
                    [0, 1, random.randint(-intensity, intensity)]])
    return cv2.warpAffine(img, M, (w, h), borderMode=cv2.BORDER_REPLICATE)


def apply_parallax(img, frame_num, total_frames, intensity, direction):
    """direction (+1/-1) is chosen ONCE per cut by the caller -> smooth pan."""
    h, w = img.shape[:2]
    p = frame_num / max(1, total_frames)
    ox = int(direction * intensity * np.sin(p * np.pi))
    oy = int(intensity * 0.3 * np.cos(p * np.pi * 2))
    M = np.float32([[1, 0, ox], [0, 1, oy]])
    return cv2.warpAffine(img, M, (w, h), borderMode=cv2.BORDER_REPLICATE)


def zoom_blend_frame(prev_img, cur_img, i, n, zoom_in, color_boost):
    """One frame of a zoom transition (frame i of n)."""
    h, w = cur_img.shape[:2]
    p = i / max(1, n)
    scale = (1.0 + p * 0.3) if zoom_in else (1.3 - p * 0.3)
    base = prev_img if p < 0.5 else cur_img
    nw, nh = int(w * scale), int(h * scale)
    z = cv2.resize(base, (nw, nh))
    if scale > 1.0:
        sx, sy = (nw - w) // 2, (nh - h) // 2
        out = z[sy:sy + h, sx:sx + w]
    else:
        out = cv2.resize(z, (w, h))
    if color_boost:
        hsv = cv2.cvtColor(out, cv2.COLOR_BGR2HSV).astype(np.float32)
        hsv[:, :, 1] = np.clip(hsv[:, :, 1] * 1.5, 0, 255)
        out = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)
    return out


# ---- fast "static" look (v2): chromatic by slicing + one combined mask ----
def chromatic_shift_fast(img, shift):
    """Same look as apply_chromatic (R right, B left, edge replicated) but
    with array slicing instead of two warpAffine calls (~10x faster)."""
    s = int(shift)
    if s <= 0:
        return img
    out = img.copy()
    out[:, s:, 2] = img[:, :-s, 2]
    out[:, :s, 2] = img[:, :1, 2]
    out[:, :-s, 0] = img[:, s:, 0]
    out[:, -s:, 0] = img[:, -1:, 0]
    return out


def build_combined_mask(h, w, vignette_strength=None, scanline_intensity=None):
    """Vignette and scanlines multiplied into one float mask (or None)."""
    m = None
    if vignette_strength:
        m = build_vignette_mask(h, w, vignette_strength)
    if scanline_intensity:
        sm = build_scanline_mask(h, w, scanline_intensity)
        m = sm if m is None else m * sm
    return m


# ---------------------------------------------------------------------------
# Transitions between two cuts (frame i of n). prev/cur are raw BGR frames.
# ---------------------------------------------------------------------------
import functools
import math

TRANSITIONS = ["zoom", "ghost", "zoomblur", "whip", "flash", "tiles"]
TRANSITION_FRAMES = {"ghost": 6, "zoomblur": 5, "whip": 4, "flash": 4, "tiles": 8}   # zoom: from settings
_WARM_WHITE = (200, 225, 255)          # BGR, slightly pink/warm


def _p(i, n):
    return (i + 0.5) / max(1, n)


def ghost_frame(prev, cur, i, n, flash=0.3):
    """Double exposure: both pictures overlap, with a warm over-exposure pulse."""
    p = _p(i, n)
    out = cv2.addWeighted(prev, 1 - p, cur, p, 0)
    f = flash * math.sin(p * math.pi)
    if f > 0.01:
        out = cv2.addWeighted(out, 1 - f, np.full_like(out, _WARM_WHITE), f, 0)
    return out


def zoom_blur_frame(prev, cur, i, n, samples=8):
    """Radial blur: several zoom levels of the picture averaged (peaks mid-transition)."""
    p = _p(i, n)
    base = prev if p < 0.5 else cur
    h, w = base.shape[:2]
    amount = 0.04 + 0.2 * math.sin(p * math.pi)
    acc = np.zeros(base.shape, np.float32)
    for k in range(samples):
        sc = 1.0 + amount * k / (samples - 1)
        cw, ch = max(2, int(w / sc)), max(2, int(h / sc))
        x0, y0 = (w - cw) // 2, (h - ch) // 2
        acc += cv2.resize(base[y0:y0 + ch, x0:x0 + cw], (w, h), interpolation=cv2.INTER_LINEAR)
    return (acc / samples).astype(np.uint8)


def whip_frame(prev, cur, i, n, vertical=False):
    """Strong directional motion blur (whip pan)."""
    p = _p(i, n)
    base = prev if p < 0.5 else cur
    h, w = base.shape[:2]
    dim = h if vertical else w
    k = int(1 + 0.3 * dim * math.sin(p * math.pi)) | 1
    return cv2.blur(base, (1, k) if vertical else (k, 1), borderType=cv2.BORDER_REPLICATE)


@functools.lru_cache(maxsize=8)
def _round_mask(tw, th):
    m = np.zeros((th, tw), np.uint8)
    r = max(2, int(min(tw, th) * 0.12))
    cv2.rectangle(m, (r, 0), (tw - r - 1, th - 1), 255, -1)
    cv2.rectangle(m, (0, r), (tw - 1, th - r - 1), 255, -1)
    for cx, cy in ((r, r), (tw - r - 1, r), (r, th - r - 1), (tw - r - 1, th - r - 1)):
        cv2.circle(m, (cx, cy), r, 255, -1)
    return m


def tiles_frame(prev, cur, i, n, seed=0, cols=4):
    """Photo wall: the picture as a grid of slightly rotated rounded tiles,
    blurry at the start/end of the transition, sharp in the middle."""
    p = _p(i, n)
    base = prev if p < 0.5 else cur
    h, w = base.shape[:2]
    cw, ch = w // cols, h // cols
    tw, th = max(4, int(cw * 0.92)), max(4, int(ch * 0.92))
    tile = cv2.resize(base, (tw, th), interpolation=cv2.INTER_AREA)
    mask = _round_mask(tw, th)
    canvas = np.zeros_like(base)
    rs = np.random.RandomState(seed % 100000)
    slide = (p - 0.5) * 1.6                       # the wall glides diagonally through the picture
    ox, oy = slide * cw, slide * ch
    for r in range(-1, cols + 1):
        for c in range(-1, cols + 1):
            ang = float(rs.uniform(-12, 12))
            M = cv2.getRotationMatrix2D((tw / 2, th / 2), ang, 1.0)
            M[0, 2] += c * cw + (cw - tw) / 2 + ox
            M[1, 2] += r * ch + (ch - th) / 2 + oy
            t = cv2.warpAffine(tile, M, (w, h))
            m = cv2.warpAffine(mask, M, (w, h)) > 127
            canvas[m] = t[m]
    k = 1 + 2 * int(12 * abs(2 * p - 1))
    if k > 1:
        canvas = cv2.GaussianBlur(canvas, (k, k), 0)
    return canvas


def transition_frame(kind, prev, cur, i, n, zoom_in=True, color_boost=False,
                     vertical=False, seed=0):
    if kind == "ghost":
        return ghost_frame(prev, cur, i, n)
    if kind == "zoomblur":
        return zoom_blur_frame(prev, cur, i, n)
    if kind == "whip":
        return whip_frame(prev, cur, i, n, vertical)
    if kind == "flash":
        return flash_frame(prev, cur, i, n)
    if kind == "tiles":
        return tiles_frame(prev, cur, i, n, seed)
    return zoom_blend_frame(prev, cur, i, n, zoom_in, color_boost)


def flash_frame(prev, cur, i, n):
    """Bright white flash with vertical blur between two cuts."""
    p = _p(i, n)
    base = prev if p < 0.5 else cur
    h = base.shape[0]
    f = math.sin(p * math.pi)
    k = int(1 + 0.3 * h * f) | 1
    out = cv2.blur(base, (1, k), borderType=cv2.BORDER_REPLICATE)
    w = min(0.9, 0.95 * f ** 1.4)
    return cv2.addWeighted(out, 1 - w, np.full_like(out, _WARM_WHITE), w, 0)


# ---- looks ------------------------------------------------------------
def apply_glow(img, strength=0.55, tint=(1.0, 0.86, 1.0)):
    """Soft pinkish bloom: bright areas bleed into their surroundings."""
    h, w = img.shape[:2]
    small = cv2.resize(img, (max(2, w // 4), max(2, h // 4)), interpolation=cv2.INTER_AREA)
    bright = cv2.subtract(small, np.full_like(small, 110))
    bright = cv2.GaussianBlur(bright, (0, 0), max(2.0, w / 90))
    bright = np.clip(bright.astype(np.float32) * np.array(tint, np.float32) * 1.6, 0, 255).astype(np.uint8)
    soft = cv2.GaussianBlur(small, (0, 0), max(1.5, w / 160))
    soft = np.clip(soft.astype(np.float32) * np.array(tint, np.float32), 0, 255).astype(np.uint8)
    glow = cv2.addWeighted(bright, 1.0, soft, 0.35, 0)
    glow = cv2.resize(glow, (w, h), interpolation=cv2.INTER_LINEAR)
    return cv2.addWeighted(img, 1.0, glow, float(strength), 0)


def apply_exposure(img, amount):
    """Warm over-exposure pulse (amount 0..1), used on the beat."""
    a = float(max(0.0, min(1.0, amount)))
    out = cv2.convertScaleAbs(img, alpha=1.0 + 0.6 * a, beta=50 * a)
    return cv2.addWeighted(out, 1 - 0.35 * a, np.full_like(out, _WARM_WHITE), 0.35 * a, 0)


def prepare_window(img, rng):
    """Dark grayscale copy of the picture + where the colour window sits (fractions)."""
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    bg = cv2.cvtColor((g.astype(np.float32) * 0.6).astype(np.uint8), cv2.COLOR_GRAY2BGR)
    return {"bg": bg, "cy": rng.uniform(0.28, 0.5), "hf": rng.uniform(0.2, 0.28)}


def color_window(img, win, p):
    """Black/white picture with a coloured strip (window with shadow) gliding in from the right."""
    h, w = img.shape[:2]
    out = win["bg"].copy()
    ww, hh = int(w * 0.84), int(h * win["hf"])
    y0 = int(h * win["cy"] - hh / 2)
    ease = 1 - (1 - min(1.0, max(0.0, p))) ** 3
    x0 = int(w * 0.08 + (1 - ease) * w)

    def clip(x, y, cw, ch):
        xa, ya, xb, yb = max(0, x), max(0, y), min(w, x + cw), min(h, y + ch)
        return xa, ya, xb, yb
    sx, sy, ex, ey = clip(x0 + 7, y0 + 9, ww, hh)
    if ex > sx and ey > sy:                                   # drop shadow
        out[sy:ey, sx:ex] = (out[sy:ey, sx:ex].astype(np.float32) * 0.35).astype(np.uint8)
    xa, ya, xb, yb = clip(x0, y0, ww, hh)
    if xb > xa and yb > ya:
        out[ya:yb, xa:xb] = img[ya:yb, xa:xb]
        cv2.rectangle(out, (xa, ya), (xb - 1, yb - 1), (200, 200, 200), 1)
    return out


def apply_punch(img, amount):
    """Beat 'punch': zoom in by up to ~8 % (amount 0..1+), centre fixed."""
    a = float(max(0.0, min(1.6, amount)))
    if a < 0.02:
        return img
    h, w = img.shape[:2]
    z = 1.0 + 0.08 * a
    M = cv2.getRotationMatrix2D((w / 2, h / 2), 0, z)
    return cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
