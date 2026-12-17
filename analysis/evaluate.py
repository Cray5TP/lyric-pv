"""Measure lyric-pv on this machine and write analysis/results.json.

    python analysis/evaluate.py            # full run (about 5 minutes)

1. speed:    frames/s at 1080p and 720p, renderer only and renderer + x264 encode (median of 3 runs)
2. timing:   line onset error in ms, measured from rendered frames (first frame whose pixels differ from
             the text-free background), at 30 and 60 fps
3. beat sync: generated songs with known beat times; lyric timestamps get SIMULATED human jitter;
             onset error against the TRUE beat time with snapping off and on
"""
import json
import pathlib
import platform
import statistics
import subprocess
import sys
import tempfile
import time

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from lyric_pv import Renderer, __version__, detect_beats, parse_lyrics  # noqa: E402
from lyric_pv.lyrics import Line  # noqa: E402
from lyric_pv.synth import make_song  # noqa: E402
from lyric_pv.video import render_video  # noqa: E402

DEMO = ROOT / "examples" / "demo.lrc"
BAND = (0.15, 0.85)  # rows (fraction of height) searched for text; the progress bar lives below
WORDS = ["Lights", "Turn it up", "Hold the note", "Right on time", "Keep the beat", "Say it loud"]


def cpu_name() -> str:
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_Processor).Name"],
                             capture_output=True, text=True, timeout=20).stdout.strip()
        if out:
            return out
    except Exception:
        pass
    return platform.processor() or platform.machine()


def onset(ln: Line, grid, size: tuple, fps: float) -> float:
    """Time of the first frame where ln's pixels differ from the text-free background.
    The line is rendered alone, so the exit of the previous line cannot be mistaken for it."""
    r = Renderer([ln], grid, size=size, fps=fps)
    return first_visible(r, r.timed[0].t_in)


def first_visible(r: Renderer, t_line: float, search: float = 0.7) -> float:
    y0, y1 = int(r.h * BAND[0]), int(r.h * BAND[1])
    k = int((t_line - 0.1) * r.fps)
    while k / r.fps < t_line + search:
        t = k / r.fps
        d = np.abs(r.frame(t)[y0:y1].astype(np.int16) - r.background(t)[y0:y1].astype(np.int16)).max(axis=2)
        if (d > 24).sum() >= 40:
            return t
        k += 1
    raise RuntimeError(f"line at {t_line} never became visible")


def stats(errs: list[float]) -> dict:
    a = np.abs(np.array(errs))
    return {"n": len(errs), "mean_ms": round(float(np.mean(errs)), 1), "mean_abs_ms": round(float(a.mean()), 1),
            "median_abs_ms": round(float(np.median(a)), 1), "p95_abs_ms": round(float(np.percentile(a, 95)), 1),
            "max_abs_ms": round(float(a.max()), 1), "within_1_frame_pct": None}


def speed(lines: list[Line], grid) -> dict:
    res = {}
    for name, size in (("1080p", (1920, 1080)), ("720p", (1280, 720))):
        r = Renderer(lines, grid, size=size, fps=30)
        ts = [i / 30 for i in range(int(r.duration * 30))]  # every frame of the video, same set the encoder gets
        for t in ts[:30]:
            r.frame(t)  # warm-up: gradient tables
        fr = []
        for _ in range(3):
            r._scaled.clear()  # each run starts with a cold glyph-scale cache, like a fresh process
            t0 = time.perf_counter()
            for t in ts:
                r.frame(t)
            fr.append(len(ts) / (time.perf_counter() - t0))
        enc = []
        with tempfile.TemporaryDirectory() as tmp:
            for i in range(3):
                enc.append(render_video(r, str(pathlib.Path(tmp) / f"o{i}.mp4"))["fps"])
        res[name] = {"frames_only_fps": round(statistics.median(fr), 1), "frames_only_runs": [round(x, 1) for x in fr],
                     "with_x264_fps": round(statistics.median(enc), 1), "with_x264_runs": enc,
                     "video_seconds": round(r.duration, 2), "realtime_x_with_x264": round(statistics.median(enc) / 30, 2)}
        print(name, res[name])
    return res


def timing(lines: list[Line]) -> dict:
    res = {}
    for fps in (30, 60):
        errs = [(onset(ln, None, (1280, 720), fps) - ln.start) * 1000 for ln in lines]  # no grid: times as written
        s = stats(errs)
        s["frame_ms"] = round(1000 / fps, 1)
        s["within_1_frame_pct"] = round(100 * sum(e <= 1000 / fps + 1e-6 for e in errs) / len(errs), 1)
        res[f"{fps}fps"] = s
        print(fps, s)
    return res


def beat_sync(fps: float) -> dict:
    rng = np.random.default_rng(2026)
    songs, off_err, on_err, det = [], [], [], []
    for bpm in (88, 96, 104, 112, 120, 128, 136, 144):
        off = float(0.2 + 0.4 * rng.random())
        x, true = make_song(bpm, 24, off, sr=22050, seed=int(rng.integers(1000, 10**6)))
        g = detect_beats(x, 22050)
        pos = np.array([abs(true - t).min() for t in g.times if true[0] <= t <= true[-1]]) * 1000
        det.append({"bpm_true": bpm, "bpm_detected": round(g.bpm, 3), "beat_pos_mean_abs_ms": round(float(pos.mean()), 2)})
        picks = rng.choice(np.arange(2, len(true) - 6, 4), 5, replace=False)
        lines = []
        for j, k in enumerate(sorted(picks)):
            written = float(true[k] + rng.uniform(-0.08, 0.08))  # SIMULATED hand-timed jitter, +-80 ms
            lines.append(Line(written, true[k] + 1.9, WORDS[j % len(WORDS)], [False] * len(WORDS[j % len(WORDS)])))
        for grid, bucket in ((None, off_err), (g, on_err)):
            for ln, k in zip(lines, sorted(picks)):
                bucket.append((onset(ln, grid, (1280, 720), fps) - true[k]) * 1000)
    out = {"fps": fps, "lines": len(off_err), "snap_off": stats(off_err), "snap_on": stats(on_err), "detection": det}
    for key in ("snap_off", "snap_on"):
        a = np.abs(np.array(off_err if key == "snap_off" else on_err))
        out[key]["within_20ms_pct"] = round(float((a <= 20).mean() * 100), 1)
        out[key]["within_40ms_pct"] = round(float((a <= 40).mean() * 100), 1)
        del out[key]["within_1_frame_pct"]
    print(fps, out["snap_off"], out["snap_on"])
    return out


if __name__ == "__main__":
    lines = parse_lyrics(DEMO.read_text(encoding="utf-8"))
    x, _ = make_song(120, 24, 0.5, sr=22050)
    grid = detect_beats(x, 22050)
    ffv = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True).stdout.splitlines()[0]
    import PIL
    res = {"machine": {"cpu": cpu_name(), "threads": __import__("os").cpu_count(), "os": platform.platform(),
                       "python": platform.python_version(), "numpy": np.__version__, "pillow": PIL.__version__, "ffmpeg": ffv,
                       "lyric_pv": __version__, "date": time.strftime("%Y-%m-%d")},
           "demo": {"lines": len(lines), "bpm_detected": round(grid.bpm, 3)}}
    res["speed"] = speed(lines, grid)
    res["timing_as_written"] = timing(lines)
    res["beat_sync"] = {"30fps": beat_sync(30), "60fps": beat_sync(60)}
    (ROOT / "analysis" / "results.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print("wrote analysis/results.json")
