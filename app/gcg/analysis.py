"""Song analysis: tempo, beats and drops (librosa). Results are cached."""
from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
from dataclasses import dataclass, field, asdict
from pathlib import Path

import numpy as np

from .audio import find_ffmpeg

SR = 22050
HOP = 512
CACHE_VERSION = 1


@dataclass
class Timeline:
    duration: float = 0.0
    bpm: float = 0.0
    beats: list = field(default_factory=list)    # seconds
    drops: list = field(default_factory=list)    # seconds (snapped to a beat)

    def beats_until(self, t_end):
        return [b for b in self.beats if b < t_end]


def _decode(path, ff):
    """MP3/anything -> mono 22.05 kHz float32 array via ffmpeg (no codec issues)."""
    with tempfile.TemporaryDirectory() as td:
        wav = Path(td) / "a.wav"
        r = subprocess.run([ff, "-y", "-v", "error", "-i", str(path), "-ac", "1",
                            "-ar", str(SR), str(wav)], capture_output=True)
        if r.returncode != 0:
            raise RuntimeError(r.stderr.decode("utf-8", "replace")[-300:])
        import soundfile as sf
        y, _ = sf.read(str(wav), dtype="float32")
        return y


def find_drops(y, sr=SR, beats=None, window=2.0, ratio=2.0, min_gap=8.0):
    """Drop = bass/energy suddenly much louder than the seconds before.

    Heuristic, works best on electronic music. Returns seconds."""
    import librosa
    S = np.abs(librosa.stft(y, n_fft=2048, hop_length=HOP))
    freqs = librosa.fft_frequencies(sr=sr, n_fft=2048)
    low = S[freqs < 150].sum(axis=0) + 0.3 * S[(freqs >= 150) & (freqs < 2000)].sum(axis=0)
    fps = sr / HOP
    w = max(1, int(window * fps))
    if len(low) < 2 * w + 1:
        return []
    c = np.concatenate([[0], np.cumsum(low)])
    idx = np.arange(w, len(low) - w)
    before = (c[idx] - c[idx - w]) / w
    after = (c[idx + w] - c[idx]) / w
    r = after / (before + 1e-9)
    loud = np.percentile(low, 70)
    cand = np.where((r > ratio) & (after > 0.5 * loud))[0]
    drops, last = [], -1e9
    # take the strongest ratio inside each cluster of candidates
    i = 0
    while i < len(cand):
        j = i
        while j + 1 < len(cand) and cand[j + 1] - cand[j] < fps:
            j += 1
        k = cand[i:j + 1][np.argmax(r[cand[i:j + 1]])]
        t = (idx[k]) / fps
        if t - last >= min_gap:
            drops.append(float(t))
            last = t
        i = j + 1
    if beats is not None and len(beats):
        b = np.asarray(beats)
        drops = [float(b[np.argmin(np.abs(b - t))]) for t in drops]
    return drops


def analyze_song(path, cache_dir=None, ffmpeg=None) -> Timeline:
    path = Path(path)
    ff = ffmpeg or find_ffmpeg()
    if not ff:
        raise RuntimeError("FFmpeg not found (needed to read the song).")
    cache_file = None
    if cache_dir:
        st = path.stat()
        key = hashlib.sha1(f"{path.name}|{st.st_size}|{int(st.st_mtime)}|{CACHE_VERSION}"
                           .encode()).hexdigest()[:16]
        Path(cache_dir).mkdir(parents=True, exist_ok=True)
        cache_file = Path(cache_dir) / f"{key}.json"
        if cache_file.exists():
            try:
                return Timeline(**json.loads(cache_file.read_text()))
            except Exception:
                pass
    import librosa
    y = _decode(path, ff)
    tempo, beat_frames = librosa.beat.beat_track(y=y, sr=SR, hop_length=HOP)
    beats = librosa.frames_to_time(beat_frames, sr=SR, hop_length=HOP)
    bpm = float(np.atleast_1d(tempo)[0])
    drops = find_drops(y, SR, beats)
    tl = Timeline(len(y) / SR, round(bpm, 1), [round(float(b), 3) for b in beats],
                  [round(d, 3) for d in drops])
    if cache_file:
        try:
            cache_file.write_text(json.dumps(asdict(tl)))
        except Exception:
            pass
    return tl
