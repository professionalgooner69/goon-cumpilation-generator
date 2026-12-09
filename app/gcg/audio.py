"""Audio helpers: song length (mutagen) and muxing (ffmpeg)."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from .i18n import tr, trf


def find_ffmpeg():
    """ffmpeg from PATH, else the one shipped by imageio-ffmpeg (if installed)."""
    p = shutil.which("ffmpeg")
    if p:
        return p
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def song_duration(path) -> float | None:
    """Length of an MP3 in seconds, or None if unreadable."""
    try:
        from mutagen import File
        f = File(str(path))
        return float(f.info.length) if f and f.info else None
    except Exception:
        return None


def list_songs(folder) -> list[Path]:
    folder = Path(folder)
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.iterdir()
                  if p.suffix.lower() in (".mp3", ".wav", ".m4a", ".ogg", ".flac"))


def mux_audio(video_path, audio_path, out_path, duration=None):
    """Combine video + audio. Returns (ok, message)."""
    ff = find_ffmpeg()
    if not ff:
        return False, "FFmpeg not found."
    cmd = [ff, "-y", "-i", str(video_path), "-i", str(audio_path),
           "-c:v", "copy", "-c:a", "aac", "-map", "0:v:0", "-map", "1:a:0"]
    if duration:
        cmd += ["-t", f"{duration:.3f}"]
    cmd += ["-shortest", str(out_path)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode == 0:
        return True, ""
    return False, r.stderr[-300:]


def check_ffmpeg() -> dict:
    """Is FFmpeg usable? -> {ok, path, version, h264, nvenc, message}.

    Looks at PATH and at the copy shipped by imageio-ffmpeg; asks ffmpeg itself
    which encoders it has. Never raises."""
    info = {"ok": False, "path": None, "version": "", "h264": False, "nvenc": False,
            "message": ""}
    ff = find_ffmpeg()
    if not ff:
        info["message"] = tr("FFmpeg wurde nicht gefunden. Ohne FFmpeg entstehen nur große Videos "
                           "ohne Ton im Video (mp4v). Lösung: start.bat erneut ausführen (installiert "
                           "imageio-ffmpeg) oder FFmpeg von ffmpeg.org installieren und in den PATH legen.")
        return info
    info["path"] = ff
    try:
        r = subprocess.run([ff, "-hide_banner", "-version"], capture_output=True, text=True, timeout=20)
        info["version"] = (r.stdout.splitlines() or [""])[0].strip()
        r = subprocess.run([ff, "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=20)
        info["h264"] = "libx264" in r.stdout
        info["nvenc"] = "h264_nvenc" in r.stdout
    except Exception as e:
        info["message"] = trf("FFmpeg gefunden ({0}), lässt sich aber nicht starten: {1}", ff, e)
        return info
    if not info["h264"]:
        info["message"] = tr("FFmpeg ist da, hat aber keinen H.264-Encoder (libx264). "
                           "Bitte eine vollständige FFmpeg-Version verwenden.")
        return info
    info["ok"] = True
    info["message"] = tr("FFmpeg ist in Ordnung") + (tr(" (NVIDIA-Beschleunigung möglich).") if info["nvenc"] else ".")
    return info
