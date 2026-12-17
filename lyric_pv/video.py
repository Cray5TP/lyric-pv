"""Encode frames to MP4 through an ffmpeg pipe (ffmpeg is called as a program, not linked)."""
from __future__ import annotations

import shutil
import subprocess
import time

from .render import Renderer


def render_video(r: Renderer, out: str, audio: str | None = None, preset: str = "veryfast", crf: int = 20) -> dict:
    """Returns timing stats: frames, seconds spent, frames per second."""
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg not found on PATH")
    n = int(round(r.duration * r.fps))
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{r.w}x{r.h}", "-r", str(r.fps), "-i", "-"]
    if audio:
        cmd += ["-i", str(audio), "-c:a", "aac", "-b:a", "192k"]
    cmd += ["-t", f"{n / r.fps:.3f}", "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", str(out)]
    t0 = time.perf_counter()
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for i in range(n):
            p.stdin.write(r.frame(i / r.fps).tobytes())
        p.stdin.close()
    except BrokenPipeError:
        pass
    err = p.stderr.read().decode(errors="replace")
    if p.wait():
        raise RuntimeError("ffmpeg failed: " + err[-400:])
    dt = time.perf_counter() - t0
    return {"frames": n, "seconds": round(dt, 2), "fps": round(n / dt, 2)}
