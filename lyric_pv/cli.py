"""Command line: render, demo, beats, fetch-font."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .beats import detect_beats, load_audio
from .fonts import find_font
from .lyrics import parse_lyrics
from .render import Renderer
from .synth import make_song, write_wav
from .video import render_video

DEMO_LRC = Path(__file__).resolve().parent.parent / "examples" / "demo.lrc"


def _size(s: str) -> tuple[int, int]:
    w, h = s.lower().split("x")
    return int(w), int(h)


def cmd_render(a: argparse.Namespace) -> None:
    lines = parse_lyrics(Path(a.lyrics).read_text(encoding="utf-8"))
    grid = None
    if a.audio and not a.no_snap:
        x, sr = load_audio(a.audio)
        grid = detect_beats(x, sr)
        print(f"beat grid: {grid.bpm:.2f} BPM, first beat at {grid.offset:.3f} s")
    r = Renderer(lines, grid, size=_size(a.size), fps=a.fps, font=a.font, snap_ms=a.snap_ms, lead_ms=a.lead_ms)
    st = render_video(r, a.output, a.audio, preset=a.preset)
    print(f"wrote {a.output}: {st['frames']} frames in {st['seconds']} s ({st['fps']} fps)")


def cmd_demo(a: argparse.Namespace) -> None:
    """Generated 120 BPM song + the bundled demo lyrics: no input files needed."""
    out = Path(a.output)
    wav = out.with_suffix(".wav")
    x, _ = make_song(120, 24, offset=0.5, sr=44100)
    write_wav(str(wav), x, 44100)
    a.lyrics, a.audio, a.no_snap = str(DEMO_LRC), str(wav), False
    cmd_render(a)


def cmd_beats(a: argparse.Namespace) -> None:
    x, sr = load_audio(a.audio)
    g = detect_beats(x, sr)
    print(f"bpm\t{g.bpm:.2f}\nfirst_beat_s\t{g.offset % g.period:.3f}")
    for t in g.times[: a.n]:
        print(f"{t:.3f}")


def cmd_font(a: argparse.Namespace) -> None:
    p = find_font()
    print(p or "download failed; Pillow's built-in font will be used")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="lyric-pv", description=__doc__)
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p: argparse.ArgumentParser) -> None:
        p.add_argument("-o", "--output", default="out.mp4")
        p.add_argument("--size", default="1920x1080", help="WIDTHxHEIGHT, both even")
        p.add_argument("--fps", type=float, default=30)
        p.add_argument("--font", help="TTF/OTF path (default: Inter, fetched on first use)")
        p.add_argument("--snap-ms", type=float, default=120, help="move line in/out times to a beat if closer than this")
        p.add_argument("--lead-ms", type=float, default=16, help="start text animation this early (default 16)")
        p.add_argument("--preset", default="veryfast", help="x264 preset")

    p = sub.add_parser("render", help="lyrics file + audio -> mp4")
    p.add_argument("lyrics")
    p.add_argument("audio", nargs="?")
    p.add_argument("--no-snap", action="store_true", help="use the lyric timestamps as written")
    common(p)
    p.set_defaults(fn=cmd_render)
    p = sub.add_parser("demo", help="render the bundled demo (generated song + original lyrics)")
    common(p)
    p.set_defaults(fn=cmd_demo)
    p = sub.add_parser("beats", help="print BPM and beat times of an audio file")
    p.add_argument("audio")
    p.add_argument("-n", type=int, default=16, help="how many beats to print")
    p.set_defaults(fn=cmd_beats)
    p = sub.add_parser("fetch-font", help="download the default font (Inter, OFL)")
    p.set_defaults(fn=cmd_font)
    a = ap.parse_args(argv)
    try:
        a.fn(a)
    except (RuntimeError, ValueError, FileNotFoundError) as e:
        sys.exit(f"error: {e}")
