"""Pure planning: decides WHICH source is shown WHEN, frame-exact.

No OpenCV, no I/O -> easy to test, and a future beat/drop timeline can
simply replace plan_segments().
"""
from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass
class Segment:
    source: int        # index into the media list
    start: int         # first frame
    frames: int        # number of frames (includes the transition at its start)
    drop: bool = False  # this cut starts on a drop (renderer adds a flash)


def plan_segments(num_sources: int, total_frames: int, fps: int,
                  min_dur: float, max_dur: float, repeat: bool = True,
                  rng: random.Random | None = None,
                  video_sources=(), clip_range=None) -> list[Segment]:
    """Fill exactly `total_frames` with cuts.

    - Every segment is at least 2 frames and the last one is cut/extended so
      the sum equals total_frames (no drift against the audio).
    - Sources are shuffled; with repeat=False planning stops when all were used.
    """
    if num_sources <= 0 or total_frames <= 0:
        return []
    rng = rng or random.Random()
    order = list(range(num_sources))
    rng.shuffle(order)
    segs: list[Segment] = []
    pos, i = 0, 0
    while pos < total_frames:
        if i >= len(order):
            if not repeat:
                break
            last = order[-1]
            rng.shuffle(order)
            if num_sources > 1 and order[0] == last:      # no immediate repeat
                order[0], order[-1] = order[-1], order[0]
            i = 0
        lo, hi = (clip_range if (clip_range and order[i] in video_sources)
                  else (min_dur, max_dur))
        n = max(2, round(rng.uniform(lo, hi) * fps))
        n = min(n, total_frames - pos)
        if segs and n < 2:                                 # tiny tail -> merge
            segs[-1].frames += n
            pos += n
            break
        segs.append(Segment(order[i], pos, n))
        pos += n
        i += 1
    return segs


def plan_on_beats(num_sources: int, total_frames: int, fps: int, beats: list,
                  drops: list, every: int = 1, repeat: bool = True,
                  rng: random.Random | None = None,
                  video_sources=(), clip_range=None) -> list[Segment]:
    """Cuts fall on beats (every n-th beat) and always on drops.

    Frame-exact like plan_segments; cuts closer than 2 frames are merged."""
    if num_sources <= 0 or total_frames <= 0:
        return []
    rng = rng or random.Random()
    every = max(1, int(every))
    cut_t = list(beats[::every]) + list(drops)
    frames = sorted({round(t * fps) for t in cut_t if 0 < round(t * fps) < total_frames})
    drop_frames = {round(t * fps) for t in drops}
    bounds = [0]
    for f in frames:
        if f - bounds[-1] >= 2 or f in drop_frames:
            if f - bounds[-1] >= 2:
                bounds.append(f)
    if total_frames - bounds[-1] < 2 and len(bounds) > 1:
        bounds.pop()
    bounds.append(total_frames)

    order = list(range(num_sources))
    rng.shuffle(order)
    segs, i, bi = [], 0, 0
    while bi < len(bounds) - 1:
        a, b = bounds[bi], bounds[bi + 1]
        if i >= len(order):
            if not repeat:
                break
            last = order[-1]
            rng.shuffle(order)
            if num_sources > 1 and order[0] == last:
                order[0], order[-1] = order[-1], order[0]
            i = 0
        if clip_range and order[i] in video_sources:      # video clip spans several beats
            need = round(rng.uniform(*clip_range) * fps)
            while b - a < need and bi + 2 < len(bounds):
                bi += 1
                b = bounds[bi + 1]
        segs.append(Segment(order[i], a, b - a, a in drop_frames))
        i += 1
        bi += 1
    return segs
