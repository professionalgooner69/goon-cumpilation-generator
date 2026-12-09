"""Procedural animated overlays (hearts, sparkles, plasma, splats, shapes) that are
added on top of the picture like a "screen" blend, plus optional user files
(GIF / video in the folder "overlays"). No UI code.

Every style draws on a black background at reduced size, then the layer is
scaled up and added to the frame (black = nothing changes)."""
from __future__ import annotations

import math
import random
from pathlib import Path

import cv2
import numpy as np

STYLES = ["sparkles", "neon_hearts", "drip_hearts", "splat", "plasma", "shapes"]
FILE_EXT = {".gif", ".mp4", ".webm", ".mov", ".mkv", ".avi"}
WORK_W = 540                                   # drawing width (scaled up afterwards)

# BGR colours
PINK, HOT, MAGENTA = (203, 120, 255), (170, 70, 255), (210, 50, 255)
VIOLET, LILAC, YELLOW, WHITE = (255, 70, 170), (255, 170, 220), (70, 235, 255), (255, 255, 255)
CYAN = (255, 230, 90)

_T = np.linspace(0, 2 * math.pi, 48, endpoint=False)
_HX = 16 * np.sin(_T) ** 3
_HY = -(13 * np.cos(_T) - 5 * np.cos(2 * _T) - 2 * np.cos(3 * _T) - np.cos(4 * _T))
_HEART = np.stack([_HX, _HY], axis=1) / 17.0   # unit heart, roughly in [-1, 1]


def _heart_pts(cx, cy, size, angle=0.0):
    c, s = math.cos(angle), math.sin(angle)
    p = _HEART * size
    x = cx + p[:, 0] * c - p[:, 1] * s
    y = cy + p[:, 0] * s + p[:, 1] * c
    return np.stack([x, y], axis=1).astype(np.int32)


def _glow(canvas, sigma, gain=1.0):
    b = cv2.GaussianBlur(canvas, (0, 0), sigma)
    return cv2.addWeighted(canvas, 1.0, b, gain, 0)


def _star_pts(cx, cy, r, angle, points=5, inner=0.45):
    pts = []
    for k in range(points * 2):
        rr = r if k % 2 == 0 else r * inner
        a = angle + k * math.pi / points
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return np.array(pts, np.int32)


class Overlay:
    """Base: frame(t) -> BGR layer of the final size (black background)."""

    def __init__(self, width, height, seed=0):
        self.W, self.H = int(width), int(height)
        self.s = min(1.0, WORK_W / max(1, self.W))
        self.w, self.h = max(8, int(self.W * self.s)), max(8, int(self.H * self.s))
        self.rng = random.Random(seed)

    def draw(self, t) -> np.ndarray:
        raise NotImplementedError

    def frame(self, t):
        small = self.draw(t)
        if (self.w, self.h) == (self.W, self.H):
            return small
        return cv2.resize(small, (self.W, self.H), interpolation=cv2.INTER_LINEAR)


class Sparkles(Overlay):
    def __init__(self, width, height, seed=1):
        super().__init__(width, height, seed)
        r = self.rng
        self.dots = [(r.random(), r.random(), r.uniform(1.2, 4.5), r.uniform(0.4, 1.3),
                      r.random(), r.random() < 0.25, r.uniform(-0.03, 0.03)) for _ in range(70)]
        self.hearts = [(r.random(), r.random(), r.uniform(8, 18), r.uniform(0.03, 0.08), r.random())
                       for _ in range(9)]

    def draw(self, t):
        c = np.zeros((self.h, self.w, 3), np.uint8)
        k = self.w / 540.0
        for x, y, rad, f, ph, star, dr in self.dots:
            a = (math.sin(2 * math.pi * (t * f + ph)) + 1) / 2
            if a < 0.15:
                continue
            cx, cy = int(((x + dr * t) % 1) * self.w), int(((y - 0.01 * t) % 1) * self.h)
            col = tuple(int(v * a) for v in (WHITE if rad > 2.5 else LILAC))
            cv2.circle(c, (cx, cy), max(1, int(rad * k * (0.6 + 0.6 * a))), col, -1, cv2.LINE_AA)
            if star and rad > 2:
                L = int(rad * 3.2 * k * a)
                cv2.line(c, (cx - L, cy), (cx + L, cy), col, 1, cv2.LINE_AA)
                cv2.line(c, (cx, cy - L), (cx, cy + L), col, 1, cv2.LINE_AA)
        for x, y, size, sp, ph in self.hearts:
            cy = int(((y - sp * t) % 1.2 - 0.1) * self.h)
            cx = int((x + 0.03 * math.sin(2 * math.pi * (t * 0.3 + ph))) * self.w)
            a = 0.6 + 0.4 * math.sin(2 * math.pi * (t * 0.8 + ph))
            cv2.polylines(c, [_heart_pts(cx, cy, size * k * 1.4)], True,
                          tuple(int(v * a) for v in PINK), 2, cv2.LINE_AA)
        return _glow(c, 3 * k + 1, 1.3)


class NeonHearts(Overlay):
    def __init__(self, width, height, seed=2):
        super().__init__(width, height, seed)
        r = self.rng
        cols = [PINK, HOT, MAGENTA, VIOLET, WHITE]
        self.items = [(r.random(), r.random(), r.uniform(14, 44), r.uniform(0.04, 0.12),
                       r.random(), r.choice(cols), r.uniform(-0.4, 0.4)) for _ in range(16)]

    def draw(self, t):
        c = np.zeros((self.h, self.w, 3), np.uint8)
        k = self.w / 540.0
        for x, y, size, sp, ph, col, rot in self.items:
            cy = int(((y - sp * t) % 1.3 - 0.15) * self.h)
            cx = int((x + 0.04 * math.sin(2 * math.pi * (t * 0.25 + ph))) * self.w)
            pulse = 1 + 0.12 * math.sin(2 * math.pi * (t * 1.2 + ph))
            ang = rot * math.sin(2 * math.pi * (t * 0.2 + ph))
            pts = _heart_pts(cx, cy, size * k * pulse, ang)
            cv2.polylines(c, [pts], True, col, max(2, int(3 * k)), cv2.LINE_AA)
            cv2.polylines(c, [pts], True, WHITE, 1, cv2.LINE_AA)
        return _glow(_glow(c, 4 * k + 1, 1.2), 10 * k + 2, 0.9)


class DripHearts(Overlay):
    def __init__(self, width, height, seed=3):
        super().__init__(width, height, seed)
        r = self.rng
        self.items = [(r.random(), r.random(), r.uniform(10, 34), r.uniform(0.01, 0.05), r.random(),
                       r.choice([PINK, HOT, MAGENTA, LILAC]), r.random() < 0.5, r.uniform(-0.3, 0.3))
                      for _ in range(46)]
        self.dots = [(r.random(), r.random(), r.uniform(1.5, 3.5), r.random()) for _ in range(30)]

    def draw(self, t):
        c = np.zeros((self.h, self.w, 3), np.uint8)
        k = self.w / 540.0
        for x, y, size, sp, ph, col, drip, rot in self.items:
            cy = int(((y + sp * t) % 1.2 - 0.1) * self.h)           # slowly sinking
            cx = int((x + 0.015 * math.sin(2 * math.pi * (t * 0.3 + ph))) * self.w)
            s = size * k * (1 + 0.08 * math.sin(2 * math.pi * (t * 1.5 + ph)))
            pts = _heart_pts(cx, cy, s, rot)
            cv2.fillPoly(c, [pts], tuple(int(v * 0.55) for v in col), cv2.LINE_AA)
            cv2.polylines(c, [pts], True, col, max(1, int(2 * k)), cv2.LINE_AA)
            cv2.circle(c, (int(cx - s * 0.35), int(cy - s * 0.35)), max(1, int(s * 0.12)), WHITE, -1, cv2.LINE_AA)
            if drip:
                L = int(s * (0.9 + 0.6 * ((t * 0.5 + ph) % 1)))
                cv2.line(c, (cx, int(cy + s * 0.8)), (cx, int(cy + s * 0.8) + L), col, max(1, int(2 * k)), cv2.LINE_AA)
                cv2.circle(c, (cx, int(cy + s * 0.8) + L), max(1, int(s * 0.14)), col, -1, cv2.LINE_AA)
        for x, y, r_, ph in self.dots:
            a = (math.sin(2 * math.pi * (t * 0.9 + ph)) + 1) / 2
            cv2.circle(c, (int(x * self.w), int(y * self.h)), max(1, int(r_ * k)),
                       tuple(int(v * a) for v in YELLOW), -1, cv2.LINE_AA)
        return _glow(c, 3 * k + 1, 0.8)


class Splat(Overlay):
    """Paint bursts (pink / yellow / violet) that grow fast, hold and fade."""
    PERIOD = 1.7

    def _burst(self, canvas, rnd, cx, cy, R, col, grow, k):
        cv2.circle(canvas, (cx, cy), max(1, int(R * grow * 0.55)), col, -1, cv2.LINE_AA)
        for _ in range(16):
            a = rnd.uniform(0, 2 * math.pi)
            L = R * rnd.uniform(0.7, 1.7) * grow
            w0 = max(1, int(R * rnd.uniform(0.08, 0.2) * k))
            x1, y1 = cx + L * math.cos(a), cy + L * math.sin(a)
            cv2.line(canvas, (cx, cy), (int(x1), int(y1)), col, w0, cv2.LINE_AA)
            cv2.circle(canvas, (int(x1), int(y1)), max(1, int(w0 * 1.3)), col, -1, cv2.LINE_AA)
        for _ in range(9):
            a = rnd.uniform(0, 2 * math.pi)
            d = R * rnd.uniform(1.4, 2.4) * grow
            cv2.circle(canvas, (int(cx + d * math.cos(a)), int(cy + d * math.sin(a))),
                       max(1, int(R * rnd.uniform(0.05, 0.14) * k)), col, -1, cv2.LINE_AA)

    def draw(self, t):
        c = np.zeros((self.h, self.w, 3), np.uint8)
        k = self.w / 540.0
        n, lt = int(t // self.PERIOD), t % self.PERIOD
        rnd = random.Random(n * 7919 + 13)
        grow = 1 - (1 - min(1.0, lt / 0.25)) ** 3                       # fast ease-out
        fade = 1.0 if lt < 1.0 else max(0.0, 1 - (lt - 1.0) / (self.PERIOD - 1.0))
        for col in (PINK, YELLOW, VIOLET):
            cx, cy = int(rnd.uniform(0.1, 0.9) * self.w), int(rnd.uniform(0.1, 0.9) * self.h)
            self._burst(c, rnd, cx, cy, rnd.uniform(45, 95) * k, col, grow, k)
        c = (c.astype(np.float32) * fade).astype(np.uint8)
        return _glow(c, 2 * k + 1, 0.5)


class Plasma(Overlay):
    """Purple lightning / plasma filaments (ridged noise, slowly morphing)."""

    def __init__(self, width, height, seed=4):
        super().__init__(width, height, seed)
        rs = np.random.RandomState(seed)
        gh, gw = max(8, self.h // 9), max(8, self.w // 9)
        self.keys = []
        for _ in range(6):
            octs = []
            for sig in (3.0, 1.4):
                f = cv2.GaussianBlur(rs.rand(gh, gw).astype(np.float32), (0, 0), sig)
                f = (f - f.mean()) / max(1e-6, float(f.std()))      # spread the values out
                octs.append(np.clip(0.5 + 0.23 * f, 0, 1))
            self.keys.append(octs)

    def _field(self, t, o):
        x = (t * 0.9) % len(self.keys)
        i, fr = int(x), x - int(x)
        fr = (1 - math.cos(fr * math.pi)) / 2
        a, b = self.keys[i][o], self.keys[(i + 1) % len(self.keys)][o]
        return a * (1 - fr) + b * fr

    def draw(self, t):
        f1, f2 = self._field(t, 0), self._field(t + 3.1, 1)
        ridge = 1 - np.abs(2 * ((f1 * 0.65 + f2 * 0.35)) - 1)
        light = np.clip(ridge, 0, 1) ** 22                       # thin bright filaments
        base = np.clip(ridge, 0, 1) ** 5 * 0.35                 # soft violet haze
        lay = np.zeros((*ridge.shape, 3), np.float32)
        for ch, (hz, fl) in enumerate(zip(VIOLET, (255, 235, 255))):
            lay[..., ch] = base * hz * 0.7 + light * fl
        lay = cv2.resize(np.clip(lay, 0, 255).astype(np.uint8), (self.w, self.h),
                         interpolation=cv2.INTER_LINEAR)
        return (_glow(lay, 2.5 * self.w / 540 + 1, 0.7).astype(np.float32) * 0.8).astype(np.uint8)


class Shapes(Overlay):
    """Crazy neon shapes (stars, rings, triangles, diamonds, spirals, waves) flying outwards."""

    def __init__(self, width, height, seed=5):
        super().__init__(width, height, seed)
        r = self.rng
        cols = [PINK, HOT, YELLOW, CYAN, VIOLET, WHITE]
        kinds = ["star", "ring", "tri", "diamond", "spiral", "wave", "plus"]
        self.items = [(r.choice(kinds), r.uniform(0, 2 * math.pi), r.uniform(0.25, 0.6),
                       r.uniform(22, 60), r.choice(cols), r.uniform(-2, 2), r.random()) for _ in range(26)]

    def draw(self, t):
        c = np.zeros((self.h, self.w, 3), np.uint8)
        k = self.w / 540.0
        cx0, cy0 = self.w / 2, self.h / 2
        far = math.hypot(cx0, cy0)
        for kind, ang, sp, size, col, spin, ph in self.items:
            life = (t * sp * 0.5 + ph) % 1.0
            d = life * far * 1.05
            x, y = cx0 + d * math.cos(ang), cy0 + d * math.sin(ang)
            sz = size * k * (0.4 + 1.6 * life)
            a = math.sin(math.pi * min(1.0, life * 1.2))
            col2 = tuple(int(v * a) for v in col)
            th = max(2, int(3.5 * k))
            rot = spin * t
            if kind == "star":
                cv2.polylines(c, [_star_pts(x, y, sz, rot)], True, col2, th, cv2.LINE_AA)
            elif kind == "ring":
                cv2.circle(c, (int(x), int(y)), int(sz), col2, th, cv2.LINE_AA)
                cv2.circle(c, (int(x), int(y)), int(sz * 0.55), col2, 1, cv2.LINE_AA)
            elif kind == "tri":
                cv2.polylines(c, [_star_pts(x, y, sz, rot, 3, 1.0)], True, col2, th, cv2.LINE_AA)
            elif kind == "diamond":
                cv2.polylines(c, [_star_pts(x, y, sz, rot, 2, 1.0)], True, col2, th, cv2.LINE_AA)
                cv2.polylines(c, [_star_pts(x, y, sz * 0.5, rot, 2, 1.0)], True, col2, 1, cv2.LINE_AA)
            elif kind == "spiral":
                pts = [(x + sz * (j / 28) * math.cos(rot + j * 0.45), y + sz * (j / 28) * math.sin(rot + j * 0.45))
                       for j in range(48)]
                cv2.polylines(c, [np.array(pts, np.int32)], False, col2, th, cv2.LINE_AA)
            elif kind == "wave":
                pts = [(x + (j - 12) * sz / 8 * math.cos(rot), y + (j - 12) * sz / 8 * math.sin(rot)
                        + sz * 0.35 * math.sin(j * 0.9 + t * 6)) for j in range(25)]
                cv2.polylines(c, [np.array(pts, np.int32)], False, col2, th, cv2.LINE_AA)
            else:
                L = int(sz)
                cv2.line(c, (int(x - L), int(y)), (int(x + L), int(y)), col2, th, cv2.LINE_AA)
                cv2.line(c, (int(x), int(y - L)), (int(x), int(y + L)), col2, th, cv2.LINE_AA)
        return _glow(_glow(c, 2.5 * k + 1, 1.1), 8 * k + 2, 0.6)


class FileOverlay(Overlay):
    """A user clip (GIF or video) used as overlay; black = transparent."""

    def __init__(self, path, width, height):
        super().__init__(width, height)
        self.path = Path(path)
        self.cap, self.frames, self.i = None, [], 0
        if self.path.suffix.lower() == ".gif":
            try:
                from PIL import Image, ImageSequence
                with Image.open(self.path) as im:
                    for fr in ImageSequence.Iterator(im):
                        rgba = np.array(fr.convert("RGBA"), np.float32)
                        rgb = rgba[..., :3] * (rgba[..., 3:4] / 255.0)       # alpha on black
                        bgr = cv2.cvtColor(rgb.astype(np.uint8), cv2.COLOR_RGB2BGR)
                        self.frames.append(cv2.resize(bgr, (self.W, self.H), interpolation=cv2.INTER_AREA))
                        if len(self.frames) >= 90:
                            break
            except Exception:
                self.frames = []
        else:
            self.cap = cv2.VideoCapture(str(self.path))

    def restart(self):
        self.i = 0
        if self.cap is not None:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)

    def frame(self, t):
        if self.frames:
            f = self.frames[self.i % len(self.frames)]
            self.i += 1
            return f
        if self.cap is not None:
            ok, raw = self.cap.read()
            if not ok:
                self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                ok, raw = self.cap.read()
            if ok:
                return cv2.resize(raw, (self.W, self.H), interpolation=cv2.INTER_AREA)
        return np.zeros((self.H, self.W, 3), np.uint8)


_CLASSES = {"sparkles": Sparkles, "neon_hearts": NeonHearts, "drip_hearts": DripHearts,
            "splat": Splat, "plasma": Plasma, "shapes": Shapes}


def make_overlay(style, width, height, seed=0):
    return _CLASSES[style](width, height, seed or 1)


def list_overlay_files(folder):
    try:
        return sorted(p for p in Path(folder).iterdir() if p.suffix.lower() in FILE_EXT)
    except OSError:
        return []


def plan_blocks(total_frames, fps, styles, rng, lo=1.5, hi=4.0, gap_chance=0.2):
    """[(start, end, style or None, time_offset)] covering all frames."""
    blocks, pos, prev_gap = [], 0, True            # never start with, or repeat, a gap
    while pos < total_frames and styles:
        n = max(2, round(rng.uniform(lo, hi) * fps))
        n = min(n, total_frames - pos)
        gap = (not prev_gap) and rng.random() < gap_chance
        style = None if gap else rng.choice(styles)
        prev_gap = gap
        blocks.append((pos, pos + n, style, rng.uniform(0, 40)))
        pos += n
    return blocks


def blend(frame, layer, strength=0.9):
    """Screen-like add: black in the layer leaves the picture untouched."""
    return cv2.addWeighted(frame, 1.0, layer, float(strength), 0)
