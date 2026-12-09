"""Renders the compilation. Knows nothing about the console or any UI:
it gets Settings + media, reports progress via a callback and can be
cancelled with a threading.Event."""
from __future__ import annotations

import multiprocessing as mp
import os
import queue as _queue
import random
import shutil
import tempfile
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from . import effects as fx
from .media import ImageCache, auto_resolution
from .encoder import open_sink
from .planner import plan_segments, plan_on_beats
from .progression import build_plan, stage_at, metronome_factor, metronome_sync_mult, effect_scale
from . import overlays as ov
from . import rhythm
from .audio import find_ffmpeg


@dataclass
class RenderResult:
    ok: bool
    frames: int = 0
    cancelled: bool = False
    message: str = ""
    has_audio: bool = False   # True if the audio was muxed during rendering
    encoder: str = ""


def _envelope(fn, n, fade):
    """0..1 fade-in / hold / fade-out that always fits into a cut of n frames."""
    return max(0.0, min(1.0, (fn + 1) / fade, (n - fn) / fade))


@dataclass
class Job:
    """Everything a worker needs to render any range of cuts (picklable)."""
    settings: object
    items: list
    base_dir: str
    width: int
    height: int
    fps: int
    total_frames: int
    stages: object
    eff_on: bool
    timeline: object
    ov_blocks: list
    ov_styles: list
    seed: int
    clip: object = None
    stage_offset: float = 0.0


def default_workers(total_seconds):
    """Automatic worker count: all but one core (max 8); short videos stay single-core."""
    if total_seconds < 25:
        return 1
    return max(1, min((os.cpu_count() or 2) - 1, 8))


def render(settings, items, out_path, base_dir=".", on_progress=None,
           cancel=None, rng=None, audio_path=None, timeline=None,
           plan_duration=None, sink=None, plan_timeline=None,
           stage_offset=0.0) -> RenderResult:
    """items: validated media list (see media.validate_media).
    plan_duration: length the progression phases are planned for (a preview
    renders only the first seconds of the full plan).
    sink: optional frame sink (write/close/abort/...) used instead of a file
    (live preview). plan_timeline / stage_offset: render a slice that starts
    stage_offset seconds into the song - `timeline` is then shifted to 0."""
    s = settings
    rng = rng or random.Random()
    base_dir = Path(base_dir)
    if not items:
        return RenderResult(False, message="No usable images or videos.")

    fps = int(s.base_fps)
    width, height = (tuple(s.resolution) if s.resolution else auto_resolution(items))
    width, height = max(2, width // 2 * 2), max(2, height // 2 * 2)   # h264 needs even sizes
    total_frames = max(2, round(float(s.target_duration) * fps))
    lo, hi = s.duration_range()
    fxs = s.effects

    video_idx = {i for i, it in enumerate(items) if it["kind"] == "video"}
    clip = ((float(s.video_clip_min), float(s.video_clip_max))
            if float(s.video_clip_max) > 0 else None)
    if clip:
        clip = (max(0.2, min(clip)), max(0.2, max(clip)))

    if s.speed == "beats" and timeline is not None and timeline.beats:
        end = float(s.target_duration)
        segs = plan_on_beats(len(items), total_frames, fps,
                             [b for b in timeline.beats if b < end],
                             [d for d in timeline.drops if d < end],
                             s.beat_every, s.repeat_media, rng, video_idx, clip)
    else:
        segs = plan_segments(len(items), total_frames, fps, lo, hi, s.repeat_media, rng,
                             video_idx, clip)
    if not segs:
        return RenderResult(False, message="Nothing to render.")
    planned = segs[-1].start + segs[-1].frames   # < total_frames if repeat is off

    stages, plan_warn = None, []
    if getattr(s, "progression_mode", "off") != "off":
        stages, plan_warn = build_plan(s, base_dir, float(plan_duration or s.target_duration),
                                       plan_timeline or timeline, rng)
    eff_on = getattr(s, "progression_mode", "off") == "words_metronome_effects"

    ov_styles = [st for st in ov.STYLES if fxs.get("ov_" + st)]
    if fxs.get("ov_files") and ov.list_overlay_files(base_dir / s.overlays_folder):
        ov_styles.append("files")
    ov_blocks = ov.plan_blocks(total_frames, fps, ov_styles, rng) if ov_styles else []

    job = Job(s, items, str(base_dir), width, height, fps, total_frames, stages, eff_on,
              timeline, ov_blocks, ov_styles, rng.getrandbits(31), clip, float(stage_offset))

    # --- how many processes? -----------------------------------------------
    want = int(getattr(s, "render_workers", 0) or 0)
    workers = want if want > 0 else default_workers(float(s.target_duration))
    ff = find_ffmpeg()
    workers = min(workers, max(1, len(segs) // 4))
    if not ff or workers <= 1 or sink is not None:
        workers = 1

    if workers > 1:
        res = _render_parallel(job, segs, workers, out_path, audio_path, cancel, on_progress,
                               ff, planned)
        if res is not None:
            return _finish(res, planned, total_frames, fps, plan_warn)
        # res None -> worker processes could not start: fall back to one core

    try:
        writer = sink or open_sink(out_path, width, height, fps, audio_path, float(s.target_duration))
    except Exception as e:
        return RenderResult(False, message=f"Could not start the encoder: {e}")

    def prog(written):
        if on_progress:
            on_progress("render", written, planned)

    written, cancelled, err = _run_segments(job, segs, writer, job.seed, None,
                                            (lambda: cancel is not None and cancel.is_set()), prog)
    if err:
        writer.abort()
        return RenderResult(False, written, False, err)
    if cancelled:
        writer.abort()
        return RenderResult(False, written, True, "Cancelled.")
    if not writer.close():
        return RenderResult(False, written, False,
                            "The encoder reported an error: " + writer.error())
    return _finish(RenderResult(True, written, False, "", writer.has_audio, writer.encoder),
                   planned, total_frames, fps, plan_warn)


def _finish(res, planned, total_frames, fps, plan_warn):
    if not res.ok:
        return res
    msg = res.message
    if planned < total_frames:
        extra = (f"Media ran out after {planned / fps:.1f}s "
                 f"(repeat is off) - video is shorter than the song.")
        msg = (msg + "\n" if msg else "") + extra
    if plan_warn:
        msg = (msg + "\n" if msg else "") + "\n".join(plan_warn)
    res.message = msg
    return res


# ---------------------------------------------------------------------------
# multi-core: contiguous chunks of cuts -> temp files -> ffmpeg concat (+ audio)
# ---------------------------------------------------------------------------
_W_QUEUE = None
_W_CANCEL = None


def _worker_init(q, ev):
    global _W_QUEUE, _W_CANCEL
    _W_QUEUE, _W_CANCEL = q, ev
    try:
        cv2.setNumThreads(1)
    except Exception:
        pass


def _chunk_worker(job, chunk_segs, tmp_path, chunk_id, prev_seg, seed):
    """Runs in a child process. Returns (written, cancelled, error)."""
    try:
        writer = open_sink(tmp_path, job.width, job.height, job.fps, None, None)
    except Exception as e:
        return 0, False, f"Could not start the encoder: {e}"
    last = [0]

    def prog(written):
        if written - last[0] >= 8:
            _W_QUEUE.put((chunk_id, written))
            last[0] = written

    written, cancelled, err = _run_segments(job, chunk_segs, writer, seed, prev_seg,
                                            (lambda: _W_CANCEL.is_set()), prog)
    if err or cancelled:
        writer.abort()
        return written, cancelled, err
    if not writer.close():
        return written, False, "The encoder reported an error: " + writer.error()
    _W_QUEUE.put((chunk_id, written))
    return written, False, ""


def _split_chunks(segs, workers):
    total = sum(sg.frames for sg in segs)
    target = total / workers
    chunks, cur, acc = [], [], 0
    for sg in segs:
        cur.append(sg)
        acc += sg.frames
        if acc >= target and len(chunks) < workers - 1:
            chunks.append(cur)
            cur, acc = [], 0
    if cur:
        chunks.append(cur)
    return chunks


def _render_parallel(job, segs, workers, out_path, audio_path, cancel, on_progress, ff, planned):
    from concurrent.futures import ProcessPoolExecutor
    chunks = _split_chunks(segs, workers)
    ctx = mp.get_context("spawn")
    q = ctx.Queue()
    ev = ctx.Event()
    tmpdir = tempfile.mkdtemp(prefix="gcg_")
    files = [os.path.join(tmpdir, f"part{i:02d}.mp4") for i in range(len(chunks))]
    index_of = {id(sg): i for i, sg in enumerate(segs)}
    try:
        ex = ProcessPoolExecutor(max_workers=len(chunks), mp_context=ctx,
                                 initializer=_worker_init, initargs=(q, ev))
    except Exception:
        shutil.rmtree(tmpdir, ignore_errors=True)
        return None
    futs = []
    try:
        for i, ch in enumerate(chunks):
            first = index_of[id(ch[0])]
            prev = segs[first - 1].source if first > 0 else None
            futs.append(ex.submit(_chunk_worker, job, ch, files[i], i,
                                  prev, job.seed + 7919 * (i + 1)))
        done_frames = [0] * len(chunks)
        while True:
            if cancel is not None and cancel.is_set():
                ev.set()
            try:
                for _ in range(50):                    # drain, but re-check cancel often
                    cid, w = q.get(timeout=0.2)
                    done_frames[cid] = max(done_frames[cid], w)
            except _queue.Empty:
                pass
            if on_progress:
                on_progress("render", sum(done_frames), planned)
            if all(f.done() for f in futs):
                break
        results = []
        for f in futs:
            try:
                results.append(f.result())
            except Exception as e:                      # worker crashed / could not start
                results.append((0, False, f"Worker error: {e}"))
    finally:
        ex.shutdown(wait=True, cancel_futures=True)
        try:
            q.close()
        except Exception:
            pass

    try:
        if any(r[1] for r in results) or (cancel is not None and cancel.is_set()):
            return RenderResult(False, sum(r[0] for r in results), True, "Cancelled.")
        errs = [r[2] for r in results if r[2]]
        if errs:
            if all(r[0] == 0 for r in results):         # nothing ran: let the caller retry single-core
                return None
            return RenderResult(False, sum(r[0] for r in results), False, errs[0])
        if on_progress:
            on_progress("render", planned, planned)
        listing = os.path.join(tmpdir, "list.txt")
        with open(listing, "w", encoding="utf-8") as fh:
            for p in files:
                fh.write("file '" + p.replace("\\", "/").replace("'", "'\\''") + "'\n")
        from .encoder import pick_encoder
        ok, msg = concat_parts(ff, listing, out_path, audio_path, job.settings.target_duration)
        if not ok:
            return RenderResult(False, sum(r[0] for r in results), False,
                                "Joining the parts failed: " + msg)
        return RenderResult(True, sum(r[0] for r in results), False, "",
                            bool(audio_path), pick_encoder(ff))
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def concat_parts(ff, listing, out_path, audio_path, duration):
    import subprocess
    cmd = [ff, "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", listing]
    if audio_path:
        cmd += ["-i", str(audio_path), "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{float(duration):.3f}"]
    else:
        cmd += ["-c", "copy"]
    cmd += ["-movflags", "+faststart", str(out_path)]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode == 0:
        return True, ""
    return False, r.stderr.decode("utf-8", "replace")[-300:]


# ---------------------------------------------------------------------------
# the actual frame loop (used by the single-core path and by every worker)
# ---------------------------------------------------------------------------
def _run_segments(job, segs, writer, seed, prev_seg, is_cancelled, progress):
    """Renders `segs` into `writer`. Returns (frames_written, cancelled, error)."""
    s, items = job.settings, job.items
    base_dir = Path(job.base_dir)
    width, height, fps = job.width, job.height, job.fps
    fxs = s.effects
    stages, eff_on = job.stages, job.eff_on
    rng = random.Random(seed)
    clock = rhythm.BeatClock(job.timeline)
    sync = clock.ok
    cache = ImageCache(width, height)

    gif_frames, gif_ms = [], 0
    if fxs.get("gif"):
        gp = Path(s.gif_path)
        gp = gp if gp.is_absolute() else base_dir / gp
        if gp.exists():
            gif_frames, gif_ms = fx.load_gif_frames(
                gp, int(width * s.gif_scale), s.gif_speed_multiplier)
    pngs = []
    if fxs.get("png"):
        for p in s.png_paths:
            pp = Path(p) if Path(p).is_absolute() else base_dir / p
            img = cv2.imdecode(np.fromfile(str(pp), dtype=np.uint8), cv2.IMREAD_UNCHANGED) \
                if pp.exists() else None
            if img is not None:
                pngs.append(img)
    mask = fx.build_combined_mask(
        height, width,
        s.vignette_strength if fxs.get("vignette") else None,
        s.scanline_intensity if fxs.get("scanlines") else None)
    chroma_px = int(s.chromatic_shift) if fxs.get("chromatic") else 0

    def static_look(img):
        """Vignette + scanlines + chromatic: identical for every frame of a
        still image, so we compute it once per image, not per frame."""
        if fxs.get("glow"):
            img = fx.apply_glow(img, float(s.glow_strength))
        if chroma_px:
            img = fx.chromatic_shift_fast(img, chroma_px)
        if mask is not None:
            img = (img * mask).astype(np.uint8)
        return img

    # --- overlays (hearts, plasma, ...): blocks planned once for the whole video ----
    ov_blocks = job.ov_blocks
    ov_files = ov.list_overlay_files(base_dir / s.overlays_folder) if "files" in job.ov_styles else []
    ov_objs, ov_i, ov_cur = {}, 0, None

    def overlay_layer(frame_no):
        nonlocal ov_i, ov_cur
        while ov_i < len(ov_blocks) - 1 and frame_no >= ov_blocks[ov_i][1]:
            ov_i += 1
        a, b, style, off = ov_blocks[ov_i]
        if style is None or not (a <= frame_no < b):
            return None
        if style == "files":
            if ov_cur != ov_i:                                     # new block: pick a file
                path = rng.choice(ov_files)
                key = ("files", str(path))
                if key not in ov_objs:
                    ov_objs[key] = ov.FileOverlay(path, width, height)
                ov_objs[key].restart()
                ov_cur = ov_i
                ov_objs["files_cur"] = ov_objs[key]
            return ov_objs["files_cur"].frame(0.0)
        if style not in ov_objs:
            ov_objs[style] = ov.make_overlay(style, width, height, seed=len(ov_objs) + 1)
        ov_cur = ov_i
        return ov_objs[style].frame((frame_no - a) / fps + off)

    styled = OrderedDict()          # path -> styled still image (small LRU)
    texts = [t for t in s.overlay_texts if t] if fxs.get("text") else []
    color = tuple(int(c) for c in s.text_color)
    beat_text = sync and int(getattr(s, "text_every_beats", 0) or 0) > 0
    bstr = float(getattr(s, "beat_strength", 1.0))
    use_punch, use_bpulse, use_bsplit = (fxs.get("punch"), fxs.get("beatpulse"),
                                         fxs.get("beatsplit"))
    split_px = max(2, int(width * 0.012))
    sync_gif = sync and getattr(s, "metronome_sync", True) and gif_frames

    written = 0
    gif_idx = 0
    gif_pos = (segs[0].start / fps) * 1000.0 / gif_ms if (gif_frames and gif_ms > 0) else 0.0
    prev_img = None
    if prev_seg is not None:
        try:
            pit = items[prev_seg]
            if pit["kind"] == "image":
                prev_img = cache.get(pit["path"])
            else:
                c = cv2.VideoCapture(pit["path"])
                c.set(cv2.CAP_PROP_POS_FRAMES, pit["frames"] // 2)
                ok, raw = c.read()
                c.release()
                if ok:
                    prev_img = fx.resize_with_padding(raw, width, height)
        except Exception:
            prev_img = None
    cancelled = False

    for si, seg in enumerate(segs):
        item = items[seg.source]
        cap = None
        # --- first picture of this cut ----------------------------------
        if item["kind"] == "image":
            cur = cache.get(item["path"])
            if cur is None:
                continue
            base = styled.get(item["path"])
            if base is None:
                base = static_look(cur)
                styled[item["path"]] = base
                if len(styled) > 12:
                    styled.popitem(last=False)
        else:
            cap = cv2.VideoCapture(item["path"])
            total = item["frames"]
            vstep = max(1.0, float(item.get("fps", fps)) / fps)   # source frames per output frame
            last_ok = max(0, total - int(seg.frames * vstep) - 1)
            cap.set(cv2.CAP_PROP_POS_FRAMES,
                    rng.randint(min(int(total * 0.1), last_ok), last_ok))
            ok, raw = cap.read()
            if not ok:
                cap.release()
                continue
            cur = fx.resize_with_padding(raw, width, height)
            base = None

        n = seg.frames
        trans, kind = 0, "zoom"
        pool = [k for k in fx.TRANSITIONS if fxs.get(k)]
        if len(pool) > 1 and "tiles" in pool and rng.random() > 0.2:
            pool.remove("tiles")                       # photo wall only now and then
        if pool and prev_img is not None and n >= 4:
            kind = rng.choice(pool)
            frames_n = int(s.zoom_transition_frames) if kind == "zoom" else fx.TRANSITION_FRAMES[kind]
            trans = min(frames_n, n // 2)
        zoom_in = rng.choice([True, False])
        direction = rng.choice([-1, 1])
        win = None
        if fxs.get("colorwindow") and item["kind"] == "image" and n >= 8 and rng.random() < 0.3:
            win = fx.prepare_window(base, rng)
        st = stage_at(stages, (seg.start + n / 2) / fps + job.stage_offset) if stages else None
        if st is not None:
            if st.words and st is stages[-1]:
                text = st.words[si % len(st.words)]       # last phase: words in order
            else:
                text = rng.choice(st.words) if st.words else None
            gfac, escale = metronome_factor(st), (effect_scale(st) if eff_on else 1.0)
            gmult = metronome_sync_mult(st)
        else:
            text = rng.choice(texts) if texts else None
            gfac, escale = 1.0, 1.0
            gmult = 1.0
        png = rng.choice(pngs) if pngs else None
        fade = max(1, min(int(s.text_fade_frames), n // 3 or 1))
        strobe_n = int(s.strobe_duration * fps)

        for fn in range(n):
            if is_cancelled():
                cancelled = True
                break
            gframe = seg.start + fn
            t = gframe / fps

            if cap is not None and fn > 0:
                for _ in range(int(round(vstep)) - 1):      # keep real speed of the clip
                    cap.grab()
                ok, raw = cap.read()
                if ok:
                    cur = fx.resize_with_padding(raw, width, height)
                    base = None

            if fn < trans:                       # transition: raw, no effects
                frame = fx.transition_frame(kind, prev_img, cur, fn, trans, zoom_in,
                                            fxs.get("saturation", False), direction > 0, seg.start)
            else:
                if base is None:                     # video frame: style per frame
                    base = static_look(cur)
                frame = base.copy()
                if item["kind"] == "video":
                    base = None
                if win is not None:
                    frame = fx.color_window(frame, win, (fn - trans) / 6.0)
                if fxs.get("pulse") and fn - trans < 5:
                    frame = fx.apply_exposure(frame, 0.45 * (1 - (fn - trans) / 5))
                if fxs.get("parallax"):
                    frame = fx.apply_parallax(frame, fn, n, int(s.parallax_intensity * escale), direction)
                if fxs.get("shake") and rng.random() < 0.3 * escale:
                    frame = fx.apply_shake(frame, max(1, int(s.shake_intensity * escale)))
                if fxs.get("glitch") and rng.random() < 0.25 * escale:
                    frame = fx.apply_glitch(frame, max(1, int(s.glitch_intensity * escale)))
                if seg.drop and fxs.get("strobe") and fn < 8:
                    frame = fx.apply_strobe(frame, 0.95 * (1 - fn / 8))   # drop flash
                elif fxs.get("strobe") and fn < strobe_n:
                    frame = fx.apply_strobe(frame, 0.8 * (1 - fn / max(1, strobe_n)))
                a = _envelope(fn, n, fade)
                if beat_text:                        # text sits on the beat grid
                    sst = stage_at(stages, t + job.stage_offset) if stages else None
                    words = (sst.words if sst is not None else texts)
                    grp, p = rhythm.text_group(clock, t, s.text_every_beats)
                    if sst is not None and sst is stages[-1] and words:
                        # last phase: all its words in a fixed order, none is skipped
                        g0 = rhythm.text_group(clock, max(sst.start - job.stage_offset, 0.0),
                                               s.text_every_beats)[0]
                        word = words[(grp - g0) % len(words)]
                    else:
                        word = rhythm.pick_word(words, grp, job.seed)
                    if word:
                        frame = fx.add_text_overlay(frame, word, rhythm.text_alpha(p),
                                                    s.text_font_scale, color, s.text_thickness)
                elif text:
                    frame = fx.add_text_overlay(frame, text, a, s.text_font_scale,
                                                color, s.text_thickness)
                if png is not None:
                    frame = fx.add_png_overlay(frame, png, a)

            if sync and (use_punch or use_bpulse or use_bsplit):
                e = clock.env(t) * bstr * (escale if eff_on else 1.0)
                if e > 0.02:
                    if use_punch:
                        frame = fx.apply_punch(frame, e)
                    if use_bpulse:
                        frame = fx.apply_exposure(frame, 0.4 * min(1.0, e))
                    if use_bsplit:
                        frame = fx.chromatic_shift_fast(frame, max(1, int(split_px * e)))

            if ov_blocks:
                layer = overlay_layer(gframe)
                if layer is not None:
                    frame = ov.blend(frame, layer, s.overlay_strength)

            if gif_frames:
                if sync_gif:
                    if gfac > 0:                   # 0 = pause: the metronome stands still
                        gif_idx = rhythm.metronome_index(clock, t, len(gif_frames),
                                                         s.gif_beats_per_loop / gmult)
                    idx = gif_idx
                else:
                    idx = int(gif_pos) if gif_ms > 0 else gframe
                    if gif_ms > 0:                 # gfac = 1 normal, 0 in a pause (stands still)
                        gif_pos += (1000.0 / fps) / gif_ms * gfac
                frame = fx.add_gif_overlay(frame, gif_frames, idx, s.gif_position)

            try:
                writer.write(frame)
            except RuntimeError as e:
                return written, False, str(e)
            written += 1
            progress(written)

        if cap is not None:
            cap.release()
        if cancelled:
            return written, True, ""
        prev_img = cur
    return written, False, ""


class ListSink:
    """Collects frames in memory (live preview). Same interface as the file sinks."""
    has_audio = False
    encoder = "memory"

    def __init__(self, max_frames=2000):
        self.frames = []
        self.max = max_frames

    def write(self, frame):
        if len(self.frames) < self.max:
            self.frames.append(frame.copy())

    def error(self):
        return ""

    def close(self):
        return True

    def abort(self):
        self.frames = []
