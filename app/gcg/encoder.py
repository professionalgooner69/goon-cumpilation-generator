"""Frame sinks: stream raw frames into ffmpeg (h264, optional NVENC, audio in
the same pass). Falls back to OpenCV's mp4v writer when ffmpeg is missing."""
from __future__ import annotations

import os
import subprocess
import tempfile

import cv2
import numpy as np

from .audio import find_ffmpeg

_encoder_cache: dict = {}


def pick_encoder(ff) -> str:
    """'h264_nvenc' if a working NVIDIA encoder exists, else 'libx264'."""
    if ff in _encoder_cache:
        return _encoder_cache[ff]
    enc = "libx264"
    try:
        r = subprocess.run(
            [ff, "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=256x256:d=0.2",
             "-c:v", "h264_nvenc", "-f", "null", "-"],
            capture_output=True, timeout=20)
        if r.returncode == 0:
            enc = "h264_nvenc"
    except Exception:
        pass
    _encoder_cache[ff] = enc
    return enc


class FfmpegSink:
    has_audio = False

    def __init__(self, ff, out_path, w, h, fps, audio=None, duration=None):
        self.out_path = str(out_path)
        self.encoder = pick_encoder(ff)
        self.has_audio = bool(audio)
        cmd = [ff, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
               "-s", f"{w}x{h}", "-r", str(fps), "-i", "-"]
        if audio:
            cmd += ["-i", str(audio)]
        cmd += ["-map", "0:v:0"] + (["-map", "1:a:0"] if audio else [])
        if self.encoder == "h264_nvenc":
            cmd += ["-c:v", "h264_nvenc", "-preset", "p4", "-rc", "vbr", "-cq", "23", "-b:v", "0"]
        else:
            cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20"]
        cmd += ["-pix_fmt", "yuv420p", "-movflags", "+faststart"]
        if audio:
            cmd += ["-c:a", "aac", "-b:a", "192k"]
            if duration:
                cmd += ["-t", f"{duration:.3f}"]
        cmd += [self.out_path]
        self._err = tempfile.TemporaryFile()
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=self._err)

    def write(self, frame):
        try:
            self.proc.stdin.write(np.ascontiguousarray(frame).data)
        except (BrokenPipeError, OSError):
            raise RuntimeError("ffmpeg stopped: " + self.error())

    def error(self):
        try:
            self._err.seek(0)
            return self._err.read().decode("utf-8", "replace")[-400:]
        except Exception:
            return ""

    def close(self) -> bool:
        try:
            self.proc.stdin.close()
        except Exception:
            pass
        rc = self.proc.wait()
        return rc == 0

    def abort(self):
        try:
            self.proc.kill()
            self.proc.wait()
        except Exception:
            pass
        try:
            os.remove(self.out_path)
        except OSError:
            pass


class Cv2Sink:
    """Fallback when ffmpeg is not available (mp4v, no audio)."""
    has_audio = False
    encoder = "mp4v"

    def __init__(self, out_path, w, h, fps):
        self.out_path = str(out_path)
        self.w = cv2.VideoWriter(self.out_path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
        if not self.w.isOpened():
            raise RuntimeError("Could not open the video writer.")

    def write(self, frame):
        self.w.write(frame)

    def error(self):
        return ""

    def close(self) -> bool:
        self.w.release()
        return True

    def abort(self):
        self.w.release()
        try:
            os.remove(self.out_path)
        except OSError:
            pass


def open_sink(out_path, w, h, fps, audio=None, duration=None):
    ff = find_ffmpeg()
    if ff:
        return FfmpegSink(ff, out_path, w, h, fps, audio, duration)
    return Cv2Sink(out_path, w, h, fps)
