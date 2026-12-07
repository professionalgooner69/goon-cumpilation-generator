"""Progression system: the video is split into 8 phases (in % of its length),
separated by PAUSE stages. UI-agnostic, no OpenCV.

Per phase: other words, metronome speed and (optionally) stronger effects.
Pause: PAUSE words, metronome stands still, pictures continue normally.
"""
from __future__ import annotations

import bisect
import random
import re
from dataclasses import dataclass, field
from pathlib import Path

PHASE_PERCENT = [(0, 10), (10, 30), (30, 50), (50, 60),
                 (60, 80), (80, 90), (90, 95), (95, 100)]
WORDS_PER_PHASE = 5          # words shown per phase (picked from the pool)
MAX_WORDS_PER_PHASE = 20     # pool size in a preset file
MAX_WORD_LENGTH = 24
SNAP_WINDOW = 1.5            # seconds: boundaries snap to beats/drops inside this window

MODES = {
    "off": "Off",
    "words_metronome": "Words + metronome",
    "words_metronome_effects": "Words + metronome + effects",
}
DEFAULT_PAUSE_WORDS = ["PAUSE", "PAUSE", "STOP", "HANDS OFF", "NO TOUCHING"]

NORMAL_WORDS = {
    1: "RELAX, BREATHE, GET COMFORTABLE, WARM UP, SLOW AND EASY, LOOK, ENJOY, FEEL IT, TAKE YOUR TIME, SETTLE IN",
    2: "WATCH, KEEP GOING, FEELS GOOD, STAY FOCUSED, DON'T STOP, GOOD, NICE, MORE, EYES ON ME, KEEP LOOKING",
    3: "SO HOT, KEEP STROKING, TOUCH IT, FASTER, JUST LIKE THAT, DON'T LOOK AWAY, FEEL THE HEAT, MORE",
    4: "HARDER, KEEP GOING, DON'T STOP NOW, UR DOING GREAT, STAY WITH ME, MORE, YES, LOVE IT",
    5: "FASTER, GOOD BOY, DON'T STOP, SO CLOSE, FOCUS, FEEL IT BUILD, YES YES YES, KEEP GOING",
    6: "ALMOST THERE, DON'T STOP, SO CLOSE, HOLD ON, FASTER, STAY WITH ME, DON'T LOOK AWAY",
    7: "ALMOST, SO CLOSE, DON'T STOP NOW, KEEP GOING, FASTER, HOLD IT, LET GO SOON",
    8: "LET GO, GIVE IN, NOW, RELEASE, SO GOOD, FINISH, YES",
}
PRO_WORDS = {
    1: "GOON, EYES ON SCREEN, GOOD BOY, FOCUS, BEGIN, BREATHE, OBEY, STAY PUT, NO ESCAPE, WATCH CLOSELY",
    2: "KEEP GOING, GOON, EYES FRONT, OBEY, DEEPER, STROKE, DON'T BLINK, GOOD BOY, MIND EMPTY, FOCUS",
    3: "SUBMIT, GOON HARDER, STROKE FOR ME, NO THINKING, LOOK, UR MINE, STAY LOCKED IN, FASTER",
    4: "DON'T STOP, GOOD GOONER, STROKE, SUBMIT, SO DEEP, KEEP WATCHING, MORE, OBEY ME",
    5: "FASTER, EDGE FOR ME, DON'T YOU DARE STOP, GOOD BOY, FOCUS, SO WEAK, KEEP EDGING, DEEPER",
    6: "EDGE, ALMOST THERE, HOLD IT, DON'T FINISH YET, STROKE FOR ME, SUBMIT, SO CLOSE",
    7: "HOLD ON, NOT YET, SO CLOSE, FASTER, DON'T STOP, OBEY, EDGE FOR ME, BEG",
    8: "GIVE IN, LET GO, NOW, SUBMIT, GOOD BOY, RELEASE, UR MINE, FINISH FOR ME",
}
DEFAULT_PRESETS = {"normal_preset": NORMAL_WORDS,
                   "professional_gooner_preset": PRO_WORDS}


@dataclass
class Stage:
    start: float                 # seconds
    end: float
    kind: str                    # "phase" | "pause"
    level: int = 1               # 1..8 (merged phases: duration-weighted mean)
    words: list = field(default_factory=list)


# ------------------------------------------------------------ presets
def split_words(line) -> list:
    """'yes baby,  touch it' -> ['YES BABY', 'TOUCH IT'] (upper case, no duplicates)."""
    out, seen = [], set()
    for part in str(line).replace("\n", ",").split(","):
        w = " ".join(part.split()).upper()
        if w and w not in seen:
            seen.add(w)
            out.append(w)
    return out


def format_preset(words: dict, pause: list, title: str = "") -> str:
    lines = [f"# {title}" if title else "# Text preset",
             "# Format: a [phase 1] .. [phase 8] header, then words separated by commas",
             "# (up to 20 per phase, 5 are picked randomly). [pause] = words in the pause.",
             "# Lines starting with # are ignored. Use English words, any case.", ""]
    for i in range(1, 9):
        lines += [f"[phase {i}]", words[i] if isinstance(words[i], str) else ", ".join(words[i]), ""]
    lines += ["[pause]", ", ".join(pause), ""]
    return "\n".join(lines)


def ensure_default_presets(folder) -> None:
    folder = Path(folder)
    try:
        folder.mkdir(parents=True, exist_ok=True)
        for name, words in DEFAULT_PRESETS.items():
            p = folder / f"{name}.txt"
            if not p.exists():
                p.write_text(format_preset(words, DEFAULT_PAUSE_WORDS, name), encoding="utf-8")
    except OSError:
        pass


def list_presets(folder) -> list:
    """Names (without .txt) of all preset files; the two defaults are created if missing."""
    ensure_default_presets(folder)
    try:
        return sorted(p.stem for p in Path(folder).glob("*.txt"))
    except OSError:
        return list(DEFAULT_PRESETS)


def parse_preset(text: str):
    """-> (phase_words {1..8: [...]}, pause_words [...], warnings [...]).

    Missing/empty phases are left out of the dict (caller falls back)."""
    phases, pause, warns = {}, [], []
    cur = None
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip().lstrip("﻿")
        if not line or line.startswith("#"):
            continue
        m = re.fullmatch(r"\[\s*(phase\s*(\d+)|pause)\s*\]", line, re.I)
        if m:
            if m.group(2):
                k = int(m.group(2))
                if 1 <= k <= 8:
                    cur = k
                else:
                    cur = None
                    warns.append(f"line {n}: phase {k} does not exist (1-8).")
            else:
                cur = "pause"
            continue
        if cur is None:
            warns.append(f"line {n}: text outside a [phase N] section ignored.")
            continue
        words = split_words(line)
        if cur == "pause":
            pause += words
        else:
            phases.setdefault(cur, [])
            phases[cur] += [w for w in words if w not in phases[cur]]
    for k, ws in list(phases.items()):
        if len(ws) > MAX_WORDS_PER_PHASE:
            warns.append(f"phase {k}: {len(ws)} words, only the first {MAX_WORDS_PER_PHASE} are used.")
            phases[k] = ws[:MAX_WORDS_PER_PHASE]
        long_ = [w for w in phases[k] if len(w) > MAX_WORD_LENGTH]
        if long_:
            warns.append(f"phase {k}: very long text may not fit the picture ({long_[0][:20]}...).")
    return phases, pause[:MAX_WORDS_PER_PHASE], warns


def load_words(folder, source: str, custom_lines=None):
    """-> (words {1..8: [...]}, pause_words, warnings). Never raises, always complete."""
    warns = []
    fallback = {i: split_words(NORMAL_WORDS[i]) for i in range(1, 9)}
    if source == "custom":
        lines = list(custom_lines or [])
        phases = {}
        for i in range(1, 9):
            ws = split_words(lines[i - 1]) if i - 1 < len(lines) else []
            if ws:
                phases[i] = ws[:MAX_WORDS_PER_PHASE]
        pause = []
    else:
        ensure_default_presets(folder)
        p = Path(folder) / f"{source}.txt"
        try:
            phases, pause, w = parse_preset(p.read_text(encoding="utf-8"))
            warns += [f"{p.name}: {x}" for x in w]
        except OSError as e:
            warns.append(f"Preset '{source}' could not be read ({e}) - using the normal preset.")
            phases, pause = {}, []
    out = {}
    for i in range(1, 9):
        if phases.get(i):
            out[i] = phases[i]
        else:
            out[i] = fallback[i]
            warns.append(f"Phase {i}: no words in '{source}' - normal preset words used.")
    return out, (pause or list(DEFAULT_PAUSE_WORDS)), warns


# ------------------------------------------------------------ planning
def _snap(t, pts, window=None):
    if not pts:
        return t
    window = SNAP_WINDOW if window is None else window
    i = bisect.bisect_left(pts, t)
    best = min(pts[max(0, i - 1):i + 1], key=lambda p: abs(p - t))
    return best if abs(best - t) <= window else t


def plan_stages(duration, pause_s=4.0, min_phase_s=8.0, snaps=()) -> list:
    """Timeline of phases and pauses (no words yet), covering [0, duration].

    - phase borders come from PHASE_PERCENT; a pause of pause_s is centred on
      each border; pause edges snap to the nearest beat/drop (within 1.5 s)
    - short videos: pauses, minimum phase length and the snap window shrink
      together, so ALL 8 phases still appear (the last, strongest ones too)
    - only if a phase is still shorter than the (shrunk) minimum it is merged
      with its neighbour (level = duration-weighted mean)."""
    T = max(1.0, float(duration))
    pts = sorted(float(x) for x in snaps)
    pause_s = max(0.0, float(pause_s))
    smallest = min(hi - lo for (lo, hi) in PHASE_PERCENT) / 100.0 * T
    need = max(0.1, float(min_phase_s) + pause_s)
    f = min(1.0, smallest / need)                 # 1 = long enough, <1 = shrink
    pause_s *= f
    min_phase_s = max(1.0, float(min_phase_s) * f * 0.75) if f < 1.0 else float(min_phase_s)
    window = SNAP_WINDOW * max(0.3, f)
    n = len(PHASE_PERCENT)
    phases, pauses, t = [], [], 0.0     # phases: [level, a, b]
    for i, (_, hi) in enumerate(PHASE_PERCENT, 1):
        if i == n:
            phases.append([float(i), t, T])
            break
        bd = hi / 100.0 * T
        if pause_s > 0:
            ps = max(t, _snap(bd - pause_s / 2, pts, window))
            pe = _snap(bd + pause_s / 2, pts, window)
            if pe < ps + pause_s * 0.5:
                pe = ps + pause_s
            ps, pe = min(ps, T), min(pe, T)
        else:
            ps = pe = max(t, min(bd, T))
        phases.append([float(i), t, ps])
        pauses.append((ps, pe))
        t = pe
    while len(phases) > 1:
        k = next((j for j, p in enumerate(phases) if p[2] - p[1] < min_phase_s), None)
        if k is None:
            break
        j = k if k < len(phases) - 1 else k - 1        # merge phases[j] and phases[j+1]
        a, b = phases[j], phases[j + 1]
        la, lb = max(0.01, a[2] - a[1]), max(0.01, b[2] - b[1])
        phases[j:j + 2] = [[(a[0] * la + b[0] * lb) / (la + lb), a[1], b[2]]]
        pauses.pop(j)
    stages = []
    for k, (lvl, a, b) in enumerate(phases):
        stages.append(Stage(a, b, "phase", max(1, min(8, int(round(lvl))))))
        if k < len(pauses) and pauses[k][1] > pauses[k][0]:
            stages.append(Stage(pauses[k][0], pauses[k][1], "pause", 0))
    return stages


def build_plan(s, base_dir, duration, timeline=None, rng=None):
    """Stages with words for Settings `s`. -> (stages, warnings)."""
    rng = rng or random.Random()
    snaps = []
    if timeline is not None:
        snaps = list(getattr(timeline, "beats", [])) + list(getattr(timeline, "drops", []))
    stages = plan_stages(duration, s.pause_seconds, s.min_phase_seconds, snaps)
    words, pause_words, warns = load_words(Path(base_dir) / s.presets_folder,
                                           s.progression_source, s.custom_phase_words)
    for st in stages:
        pool = pause_words if st.kind == "pause" else words[st.level]
        st.words = rng.sample(pool, min(WORDS_PER_PHASE, len(pool)))
    return stages, warns


def stage_at(stages, t):
    i = bisect.bisect_right([st.start for st in stages], t) - 1
    return stages[max(0, min(len(stages) - 1, i))]


def metronome_factor(st) -> float:
    """Speed multiplier for the metronome GIF: 0 in a pause, 0.4x..1.4x by level."""
    return 0.0 if st.kind == "pause" else 0.4 + (st.level - 1) / 7.0


def effect_scale(st) -> float:
    """Effect strength: 0.5 in a pause, 0.7..1.2 by level."""
    return 0.5 if st.kind == "pause" else 0.7 + 0.5 * (st.level - 1) / 7.0


def summary_lines(stages) -> list:
    fmt = lambda t: "%d:%02d" % divmod(int(round(t)), 60)
    out = []
    for st in stages:
        if st.kind == "pause":
            out.append(f"  PAUSE        {fmt(st.start)} - {fmt(st.end)}  ({st.end - st.start:.0f} s)")
        else:
            out.append(f"  Phase (lvl {st.level})  {fmt(st.start)} - {fmt(st.end)}  ({st.end - st.start:.0f} s)")
    return out
