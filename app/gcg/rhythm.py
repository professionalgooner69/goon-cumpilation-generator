"""Rhythm helpers: everything that should sit on the beat (metronome, text,
beat effects). Pure functions on a Timeline - no OpenCV, no I/O."""
from __future__ import annotations

import random

import numpy as np

BEAT_EFFECTS = ("punch", "beatpulse", "beatsplit")


class BeatClock:
    """Answers 'where in the beat are we?' for any time t (seconds)."""

    def __init__(self, timeline=None):
        b = sorted(float(x) for x in (getattr(timeline, "beats", None) or []))
        self.beats = np.asarray(b, dtype=np.float64)
        self.ok = len(self.beats) >= 2
        self.period = float(np.median(np.diff(self.beats))) if self.ok else 0.5
        self.period = max(0.15, self.period)
        self.drops = np.asarray(sorted(float(d) for d in
                                       (getattr(timeline, "drops", None) or [])), dtype=np.float64)

    def position(self, t) -> float:
        """Beat position as a float: 0.0 = first beat, 1.5 = half way to the third."""
        if not self.ok:
            return t / self.period
        b = self.beats
        if t <= b[0]:
            return (t - b[0]) / self.period
        if t >= b[-1]:
            return len(b) - 1 + (t - b[-1]) / self.period
        return float(np.interp(t, b, np.arange(len(b))))

    def index(self, t) -> int:
        return int(np.floor(self.position(t)))

    def since_beat(self, t) -> float:
        """Seconds since the last beat."""
        return (self.position(t) - np.floor(self.position(t))) * self.period

    def is_drop(self, t, tol=None) -> bool:
        if not len(self.drops):
            return False
        tol = self.period * 1.5 if tol is None else tol
        d = t - self.drops
        return bool(np.any((d >= -0.05) & (d <= tol)))

    def env(self, t, length=0.18, drop_boost=1.8) -> float:
        """1.0 right on a beat, falling linearly to 0 within `length` seconds.
        Beats right after a drop hit harder (value may exceed 1)."""
        if not self.ok:
            return 0.0
        e = max(0.0, 1.0 - self.since_beat(t) / max(0.03, length))
        if e > 0 and self.is_drop(t):
            e *= drop_boost
        return e


def metronome_index(clock, t, n_frames, beats_per_loop=2.0) -> int:
    """GIF frame so that one full loop lasts `beats_per_loop` beats."""
    if n_frames <= 0:
        return 0
    ph = (clock.position(t) / max(0.25, float(beats_per_loop))) % 1.0
    return int(ph * n_frames) % n_frames


def text_group(clock, t, every) -> tuple:
    """(group number, progress 0..1 inside the group) for text that changes
    every `every` beats."""
    every = max(1, int(every))
    pos = clock.position(t) / every
    g = int(np.floor(pos))
    return g, pos - g


def pick_word(words, group, seed=0):
    """Deterministic word for a beat group (same result in every worker)."""
    if not words:
        return None
    return random.Random(seed * 100003 + group).choice(words)


def text_alpha(p) -> float:
    """Quick fade-in, hold, fade-out inside a beat group (p = 0..1)."""
    return float(max(0.0, min(1.0, p / 0.12, (1.0 - p) / 0.25)))
