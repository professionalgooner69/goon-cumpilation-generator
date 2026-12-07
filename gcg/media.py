"""Finding media, lazy loading with a small cache (no 5 GB RAM spikes)."""
from __future__ import annotations

from collections import OrderedDict
from pathlib import Path

import cv2
import numpy as np

from .effects import resize_with_padding

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}   # .gif is NOT a still
VIDEO_EXT = {".mp4", ".mov", ".mkv", ".avi", ".webm"}


def imread_unicode(path):
    try:
        data = np.fromfile(str(path), dtype=np.uint8)
        return cv2.imdecode(data, cv2.IMREAD_COLOR)
    except Exception:
        return None


def scan_media(folder) -> list:
    """Returns [{'kind': 'image'|'video', 'path': str}, ...] sorted by name."""
    out = []
    folder = Path(folder)
    if not folder.is_dir():
        return out
    for p in sorted(folder.iterdir()):
        ext = p.suffix.lower()
        if ext in IMAGE_EXT:
            out.append({"kind": "image", "path": str(p)})
        elif ext in VIDEO_EXT:
            out.append({"kind": "video", "path": str(p)})
    return out


def probe_video(path):
    """(frames, fps) or None if unusable."""
    cap = cv2.VideoCapture(str(path))
    try:
        if not cap.isOpened():
            return None
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = cap.get(cv2.CAP_PROP_FPS) or 30
        return (total, fps) if total >= 10 else None
    finally:
        cap.release()


def validate_media(items, on_progress=None) -> list:
    """Drops unreadable files (e.g. broken 170-byte downloads)."""
    good = []
    for i, it in enumerate(items, 1):
        if it["kind"] == "image":
            img = imread_unicode(it["path"])
            if img is None or min(img.shape[:2]) < 16:
                continue
            it = dict(it, size=(img.shape[1], img.shape[0]))
        else:
            info = probe_video(it["path"])
            if not info:
                continue
            it = dict(it, frames=info[0], fps=info[1])
        good.append(it)
        if on_progress:
            on_progress("check", i, len(items))
    return good


def auto_resolution(items):
    """Median size of the first 20 images, forced to even numbers."""
    sizes = [it["size"] for it in items if it["kind"] == "image"][:20]
    if not sizes:
        return (1080, 1920)
    w = int(np.median([s[0] for s in sizes])) // 2 * 2
    h = int(np.median([s[1] for s in sizes])) // 2 * 2
    return (max(2, w), max(2, h))


class ImageCache:
    """Resized images, at most `capacity` at once."""

    def __init__(self, width, height, capacity=24):
        self.w, self.h, self.cap = width, height, capacity
        self._d = OrderedDict()

    def get(self, path):
        if path in self._d:
            self._d.move_to_end(path)
            return self._d[path]
        img = imread_unicode(path)
        if img is None:
            return None
        img = resize_with_padding(img, self.w, self.h)
        self._d[path] = img
        if len(self._d) > self.cap:
            self._d.popitem(last=False)
        return img
