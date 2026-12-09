"""Console front-end for the Goon Cumpilation Generator v2.
All asking happens HERE; the logic lives in the gcg/ package."""
import os
import sys
import threading
import subprocess
from dataclasses import replace
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent      # ...\app  (Programmcode)
ROOT_DIR = APP_DIR.parent                       # Hauptordner (start.bat, settings.json)
BASE_DIR = ROOT_DIR / "user data"               # alles, was Nutzer*innen befuellen
sys.path.insert(0, str(APP_DIR))
from gcg.layout import migrate_legacy
MIGRATED, MIGRATE_PROBLEMS = migrate_legacy(ROOT_DIR, BASE_DIR)
if MIGRATED:
    print("Moved into 'user data':", ", ".join(MIGRATED))

from gcg import i18n
i18n.set_lang("en")
from gcg.settings import (Settings, load_settings, save_settings, SPEED_PRESETS,
                          EFFECT_NAMES, AUTO_EFFECTS, MAX_VIDEO_SECONDS, EFFECT_LABEL_EN)
from gcg.media import scan_media, validate_media, auto_resolution
from gcg.audio import list_songs, song_duration, mux_audio, find_ffmpeg, check_ffmpeg
from gcg.renderer import render
from gcg.analysis import analyze_song
from gcg import effect_presets as efp
from gcg.progression import (MODES, plan_stages, summary_lines, list_presets, split_words)

try:
    import msvcrt                      # Windows only: ESC during rendering
except ImportError:
    msvcrt = None

SETTINGS_FILE = ROOT_DIR / "settings.json"


# ---------------------------------------------------------------- input
def ask_yn(prompt, default=None):
    hint = {True: "Y/n", False: "y/N", None: "y/n"}[default]
    while True:
        v = input(f"{prompt} [{hint}]: ").strip().lower()
        if not v and default is not None:
            return default
        if v in ("y", "yes"):
            return True
        if v in ("n", "no"):
            return False
        print("  [!] Please enter y or n.")


def ask_number(prompt, default=None, lo=None, hi=None):
    while True:
        suffix = f" [default: {default}]" if default is not None else ""
        v = input(f"{prompt}{suffix}: ").strip().replace(",", ".")
        if not v and default is not None:
            return default
        try:
            n = float(v)
        except ValueError:
            print("  [!] Please enter a number.")
            continue
        if (lo is not None and n < lo) or (hi is not None and n > hi):
            print(f"  [!] Must be between {lo} and {hi}.")
            continue
        return n


def header(title):
    print("\n" + "=" * 54 + f"\n  {title}\n" + "=" * 54)


def fmt_time(sec):
    return f"{int(sec // 60)}:{int(sec % 60):02d} min"


# ---------------------------------------------------------------- steps
def step_song(s):
    header("1. SONG")
    audio_dir = BASE_DIR / s.audio_folder
    audio_dir.mkdir(exist_ok=True)
    songs = list_songs(audio_dir)
    if not songs:
        print(f"  No songs in '{s.audio_folder}/'. Drop MP3 files there to use music.")
        return None, None
    print("  Tip: use a song of at least 2-3 minutes. The progression (8 phases with pauses)")
    print("  and the effects only work well with longer songs; short ones get fewer phases.")
    for i, p in enumerate(songs, 1):
        d = song_duration(p)
        short = "  <- short" if d and d < 150 else ""
        print(f"   [{i}] {p.name}  ({fmt_time(d) if d else 'length unknown'}){short}")
    print("   [0] No song (silent video)")
    while True:
        n = int(ask_number("  Choose", lo=0, hi=len(songs)))
        if n == 0:
            return None, None
        return songs[n - 1], song_duration(songs[n - 1])


def step_analysis(s, song):
    """Tempo / beats / drops of the chosen song (cached after the first run)."""
    if not song:
        return None
    print("\n  Analyzing the song (first time takes a moment)...")
    try:
        tl = analyze_song(song, BASE_DIR / "cache")
    except Exception as e:
        print(f"  [!] Song analysis failed: {e}\n      Beat-sync is not available.")
        return None
    fmt = lambda t: "%d:%02d" % divmod(int(round(t)), 60)
    print(f"  Tempo: {tl.bpm:.0f} BPM, {len(tl.beats)} beats")
    print("  Drops: " + (", ".join(fmt(d) for d in tl.drops) if tl.drops else "none found"))
    return tl


def step_media(s):
    header("2. MEDIA")
    folder = BASE_DIR / s.download_folder
    folder.mkdir(exist_ok=True)
    if ask_yn("  Download new media first (Reddit / Coomer)?", False):
        from downloader import run_downloader
        run_downloader(str(folder))
    print("  Checking files...")
    items = validate_media(scan_media(folder))
    imgs = sum(1 for i in items if i["kind"] == "image")
    print(f"  [OK] {imgs} image(s) + {len(items) - imgs} video(s) usable in '{s.download_folder}/'")
    return items


def step_speed(s, timeline=None):
    header("3. SPEED  (how long each image is shown)")
    keys = list(SPEED_PRESETS)
    for i, k in enumerate(keys, 1):
        print(f"   [{i}] {SPEED_PRESETS[k]['label']:<10} {SPEED_PRESETS[k]['desc']}")
    custom_n = len(keys) + 1
    print(f"   [{custom_n}] Custom      you enter min and max seconds")
    beats_n = None
    if timeline and timeline.beats:
        beats_n = custom_n + 1
        print(f"   [{beats_n}] Beat-sync   cuts land on the beat of the song ({timeline.bpm:.0f} BPM)"
              " and always on drops")
    top = beats_n or custom_n
    cur = keys.index(s.speed) + 1 if s.speed in keys else (
        beats_n if (s.speed == "beats" and beats_n) else custom_n)
    n = int(ask_number("  Choose", default=cur, lo=1, hi=top))
    if beats_n and n == beats_n:
        s.speed = "beats"
        beat_s = 60.0 / max(40.0, timeline.bpm)
        print("  Cut on every ... beat:")
        for k in (1, 2, 4):
            print(f"   [{k}] every {'beat' if k == 1 else str(k) + 'nd beat' if k == 2 else '4th beat'}"
                  f"  (~{beat_s * k:.2f} s per image)")
        while True:
            s.beat_every = int(ask_number("  Choose (1, 2 or 4)", default=s.beat_every if s.beat_every in (1, 2, 4) else 2,
                                          lo=1, hi=4))
            if s.beat_every in (1, 2, 4):
                break
            print("  [!] Please enter 1, 2 or 4.")
        return beat_s * s.beat_every
    if n <= len(keys):
        s.speed = keys[n - 1]
    else:
        s.speed = "custom"
        s.min_duration = ask_number("  Minimum seconds per image", s.min_duration, 0.03, 30)
        s.max_duration = ask_number("  Maximum seconds per image", max(s.max_duration, s.min_duration),
                                    s.min_duration, 60)
    lo, hi = s.duration_range()
    return (lo + hi) / 2


def step_length(s, song, song_len, avg_cut, n_media):
    header("4. LENGTH")
    if song and song_len:
        cap = min(song_len, MAX_VIDEO_SECONDS)
        print(f"  Song length: {fmt_time(song_len)}")
        if ask_yn("  Make the video as long as the song?", True):
            s.target_duration = cap
        else:
            s.target_duration = ask_number("  Video length in seconds", min(60, cap), 1, cap)
            print("  (The song will be cut at that point.)")
    else:
        s.target_duration = ask_number("  Video length in seconds", s.target_duration, 1, MAX_VIDEO_SECONDS)
    cuts = s.target_duration / avg_cut
    print(f"  ~{int(cuts)} cuts needed, you have {n_media} media file(s).")
    if cuts > n_media:
        print(f"  Each file would be shown about {cuts / max(1, n_media):.1f}x.")
        s.repeat_media = ask_yn("  Repeat images until the end?", True)
        if not s.repeat_media:
            print("  [!] Without repeat the video ends when all media was shown once.")
    else:
        s.repeat_media = True


def step_effects(s):
    header("5. EFFECTS")
    folder = BASE_DIR / s.effect_presets_folder
    names = efp.list_presets(folder)
    print("  Pick an effect preset or choose each effect yourself:")
    print("   [1] Choose each effect myself")
    for i, n in enumerate(names, 2):
        print(f"   [{i}] {n:<11} {efp.load_preset(folder, n)[2]}")
    cur = names.index(s.effect_preset) + 2 if s.effect_preset in names else 2
    pick = int(ask_number("  Choose", default=cur, lo=1, hi=len(names) + 1))
    if pick >= 2:
        _, warns = efp.apply_preset(s, folder, names[pick - 2])
        for w in warns:
            print(f"  [!] {w}")
        on = [k for k in EFFECT_NAMES if s.effects.get(k)]
        print(f"  Effects on: {', '.join(on) if on else 'none'}")
        gal = BASE_DIR / "cache" / "previews"
        if gal.is_dir():
            print(f"  (Preview GIFs of every effect: {gal})")
    else:
        s.effect_preset = ""
        labels = EFFECT_LABEL_EN
        for k in EFFECT_NAMES:
            if k == "saturation" and not s.effects.get("zoom"):
                s.effects[k] = False
                continue
            s.effects[k] = ask_yn(f"  {labels[k]}?", s.effects.get(k, False))
    if s.effects.get("text"):
        print(f"  Texts: {', '.join(s.overlay_texts)}")
        if ask_yn("  Change the texts?", False):
            raw = input("  Enter texts separated by commas: ")
            new = [t.strip().upper() for t in raw.split(",") if t.strip()]
            if new:
                s.overlay_texts = new
    if s.effects.get("strobe") or s.speed == "very_fast":
        print("  [i] Warning: strobe and very fast cuts can trigger photosensitive epilepsy.")


def step_clips(s):
    header("5b. VIDEO CLIPS  (how long a clip from a video file is shown)")
    opts = [("Like pictures (just a short cut)", 0.0, 0.0), ("1-2 seconds", 1.0, 2.0),
            ("2-4 seconds", 2.0, 4.0), ("4-8 seconds", 4.0, 8.0), ("8-15 seconds", 8.0, 15.0)]
    cur = next((i for i, o in enumerate(opts, 1)
                if (o[1], o[2]) == (s.video_clip_min, s.video_clip_max)), 3)
    for i, o in enumerate(opts, 1):
        print(f"   [{i}] {o[0]}")
    n = int(ask_number("  Choose", default=cur, lo=1, hi=len(opts)))
    s.video_clip_min, s.video_clip_max = opts[n - 1][1], opts[n - 1][2]


def step_rhythm(s, timeline):
    header("5c. RHYTHM + CPU CORES")
    has_beats = bool(timeline and timeline.beats)
    if has_beats:
        print(f"  Song: about {timeline.bpm:.0f} BPM. Metronome, text and beat effects sit on it.")
        s.metronome_sync = ask_yn("  Metronome swings with the BPM?", bool(s.metronome_sync))
        opts = [("Every cut (old behaviour)", 0), ("Every beat", 1), ("Every 2 beats", 2),
                ("Every 4 beats", 4), ("Every 8 beats", 8)]
        cur = next((i for i, o in enumerate(opts, 1) if o[1] == int(s.text_every_beats)), 3)
        print("  Text changes ...")
        for i, o in enumerate(opts, 1):
            print(f"   [{i}] {o[0]}")
        s.text_every_beats = opts[int(ask_number("  Choose", default=cur, lo=1, hi=len(opts))) - 1][1]
        if any(s.effects.get(k) for k in ("punch", "beatpulse", "beatsplit")):
            s.beat_strength = float(ask_number("  Strength of the beat effects (0.3-1.6)",
                                               default=float(s.beat_strength), lo=0.3, hi=1.6))
    else:
        print("  (No analysed song - rhythm features are skipped.)")
    n = os.cpu_count() or 1
    s.render_workers = int(ask_number(f"  CPU cores for rendering (0 = automatic, you have {n})",
                                      default=int(s.render_workers), lo=0, hi=32))


def step_progression(s, timeline):
    header("6. PROGRESSION  (8 phases with pauses)")
    print("  The video builds up in 8 phases (% of its length) with PAUSE stages in between:")
    print("  other words per phase, faster metronome, optionally stronger effects.")
    keys = list(MODES)
    for i, k in enumerate(keys, 1):
        print(f"   [{i}] {MODES[k]}")
    cur = keys.index(s.progression_mode) + 1 if s.progression_mode in keys else 1
    n = int(ask_number("  Choose", default=cur, lo=1, hi=len(keys)))
    s.progression_mode = keys[n - 1]
    if s.progression_mode == "off":
        return
    presets = list_presets(BASE_DIR / s.presets_folder)
    print("  Where do the words come from?")
    for i, p in enumerate(presets, 1):
        print(f"   [{i}] preset: {p}")
    custom_n = len(presets) + 1
    print(f"   [{custom_n}] custom: you type the words for every phase")
    cur = presets.index(s.progression_source) + 1 if s.progression_source in presets else (
        custom_n if s.progression_source == "custom" else 1)
    n = int(ask_number("  Choose", default=cur, lo=1, hi=custom_n))
    if n == custom_n:
        s.progression_source = "custom"
        lines = []
        for i in range(1, 9):
            while True:
                raw = input(f"  Words for phase {i}, separated by commas: ")
                if split_words(raw):
                    break
                print("  [!] Enter at least one word.")
            lines.append(raw)
        s.custom_phase_words = lines
    else:
        s.progression_source = presets[n - 1]
    s.pause_seconds = ask_number("  Pause length in seconds (0 = no pauses)", s.pause_seconds, 0, 20)
    s.min_phase_seconds = ask_number("  Shortest phase in seconds (shorter ones are merged)",
                                     s.min_phase_seconds, 3, 60)
    snaps = (list(timeline.beats) + list(timeline.drops)) if timeline else []
    if s.target_duration < 150:
        print("  [!] Under 2.5 minutes the phases are merged - a 3+ minute song shows the full build-up.")
    print("\n  Plan:")
    print("\n".join(summary_lines(plan_stages(s.target_duration, s.pause_seconds,
                                              s.min_phase_seconds, snaps))))
    if s.effects.get("strobe") or s.progression_mode.endswith("effects"):
        print("  [i] Effects get stronger per phase - mind the strobe warning above.")


def step_filename(s, out_dir):
    out_dir.mkdir(exist_ok=True)
    if ask_yn("\n  Enter a custom file name?", False):
        while True:
            name = input("  File name (without .mp4): ").strip()
            name = "".join(c for c in name if c not in '\\/:*?"<>|').strip().rstrip(".")
            if not name:
                print("  [!] Invalid name.")
                continue
            if (out_dir / f"{name}.mp4").exists() and not ask_yn("  File exists. Overwrite?", False):
                continue
            return f"{name}.mp4"
    highest = 0
    for f in out_dir.glob("goon_cumpilation_*.mp4"):
        try:
            highest = max(highest, int(f.stem.split("_")[-1]))
        except ValueError:
            pass
    s.auto_counter = max(highest, s.auto_counter) + 1
    return f"goon_cumpilation_{s.auto_counter:04d}.mp4"


# ---------------------------------------------------------------- render
def run_render(s, items, song, tmp_path, label="Rendering", timeline=None, plan_duration=None):
    cancel = threading.Event()

    def progress(stage, cur, total):
        if msvcrt:
            while msvcrt.kbhit():
                if msvcrt.getch() == b"\x1b":
                    cancel.set()
        pct = cur / max(1, total)
        bar = "#" * int(pct * 30)
        if getattr(progress, "last", -1) == int(pct * 200):
            return
        progress.last = int(pct * 200)
        print(f"\r  {label} [{bar:<30}] {pct * 100:5.1f}%", end="", flush=True)

    print(f"\n  {label}... " + ("(press ESC to cancel)" if msvcrt else "(Ctrl+C to cancel)"))
    try:
        res = render(s, items, tmp_path, BASE_DIR, progress, cancel, audio_path=song,
                     timeline=timeline, plan_duration=plan_duration)
    except KeyboardInterrupt:
        res = None
    print()
    if res is None or res.cancelled:
        try:
            os.remove(tmp_path)
        except OSError:
            pass
        print("  Cancelled - temporary file removed.")
        return False
    if not res.ok:
        print(f"  [X] {res.message}")
        return False
    if res.message:
        print(f"  [!] {res.message}")
    print(f"  Encoder: {res.encoder}" + ("" if res.encoder != "mp4v" else
          "  (FFmpeg not found - slower, bigger file, audio added afterwards)"))
    return res


def main():
    if os.name == "nt":
        os.system("")   # enable ANSI/UTF-8 console
    print("\n  GOON CUMPILATION GENERATOR  v2  (18+)")
    s = load_settings(SETTINGS_FILE)
    print(f"  Program folder : {ROOT_DIR}")
    print(f"  User data      : {BASE_DIR}")
    print(f"  Media (input)  : {BASE_DIR / s.download_folder}")
    print(f"  Songs          : {BASE_DIR / s.audio_folder}")
    print(f"  Videos (output): {BASE_DIR / s.output_folder}")

    ff = check_ffmpeg()
    print(f"  FFmpeg         : {ff['message']}")
    song, song_len = step_song(s)
    timeline = step_analysis(s, song)
    items = step_media(s)
    if not items:
        print("\n  [X] No usable media. Add images/videos or use the downloader.")
        return
    avg = step_speed(s, timeline)
    step_length(s, song, song_len, avg, len(items))
    step_effects(s)
    if any(i["kind"] == "video" for i in items):
        step_clips(s)
    step_rhythm(s, timeline)
    step_progression(s, timeline)

    out_dir = BASE_DIR / s.output_folder
    name = step_filename(s, out_dir)
    final, tmp = out_dir / name, out_dir / f"_temp_{name}"
    save_settings(s, SETTINGS_FILE)

    # optional quick preview: first 15 s at half size
    if ask_yn("\n  Make a quick PREVIEW first (15 s, half size)?", True):
        w, h = s.resolution or auto_resolution(items)
        ps = replace(s, target_duration=min(15, s.target_duration),
                     resolution=[max(2, w // 4 * 2), max(2, h // 4 * 2)])
        prev = out_dir / "_preview.mp4"
        pres = run_render(ps, items, song, prev, "Preview  ", timeline, plan_duration=s.target_duration)
        if not pres:
            return
        if song and not pres.has_audio:
            mux_audio(prev, song, out_dir / "_preview_audio.mp4", ps.target_duration)
            prev = out_dir / "_preview_audio.mp4"
        print(f"  Preview: {prev}")
        if os.name == "nt":
            try:
                os.startfile(str(prev))
            except Exception:
                pass
        print("  (The full video uses new random cuts, so it will look different in detail.)")
        if not ask_yn("  Render the full video now?", True):
            print("  OK - start again to change the settings.")
            return

    res = run_render(s, items, song, tmp, "Rendering", timeline)
    if not res:
        return
    if song and res.has_audio:
        os.replace(tmp, final)
    elif song:
        ok, msg = mux_audio(tmp, song, final, s.target_duration)
        if ok:
            os.remove(tmp)
        else:
            print(f"  [!] Audio could not be added: {msg}\n"
                  f"      Silent video kept: {tmp}")
            if not find_ffmpeg():
                print("      FFmpeg is not installed / not in PATH.")
            return
    else:
        os.replace(tmp, final)
    print(f"\n  [DONE] {final}")
    if os.name == "nt":
        try:
            subprocess.Popen(["explorer", "/select,", str(final)])
        except Exception:
            pass
    print("\n  Remember: drink water, take breaks, use lube :)")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n  Exited.")
    input("\n  Press Enter to close.")
