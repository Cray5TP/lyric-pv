"""Offline tests: no network, no real audio. Run: python -m pytest tests -q"""
import pathlib
import shutil
import subprocess
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from lyric_pv import Renderer, detect_beats, parse_lyrics  # noqa: E402
from lyric_pv.beats import BeatGrid  # noqa: E402
from lyric_pv.synth import make_song, write_wav  # noqa: E402
from lyric_pv.video import render_video  # noqa: E402


def test_parse_lrc_with_end_marker_and_emphasis():
    ls = parse_lyrics("# note\n[00:01.50]Turn it *up*\n[01:02.00]Next\n[01:05.25]\n")
    assert [l.start for l in ls] == [1.5, 62.0]
    assert ls[0].end == 62.0 and ls[1].end == 65.25  # blank line ends the previous one
    assert ls[0].text == "Turn it up"
    assert ls[0].emph == [False] * 8 + [True] * 2


def test_parse_tsv_and_errors():
    ls = parse_lyrics("1.0\t2.5\tHello\n3.0\tWorld\n")
    assert (ls[0].start, ls[0].end, ls[1].start, ls[1].end) == (1.0, 2.5, 3.0, 7.0)
    with pytest.raises(ValueError):
        parse_lyrics("garbage")
    with pytest.raises(ValueError):
        parse_lyrics("2.0\t1.0\tbackwards")


def test_beatgrid_snap():
    g = BeatGrid(bpm=120, offset=0.5, duration=10)
    assert g.snap(1.46) == pytest.approx(1.5)
    assert g.snap(1.25) == 1.25  # farther than tolerance: untouched
    assert len(g.times) == 20  # the grid also runs backwards to t = 0


@pytest.mark.parametrize("bpm", [90, 120, 140])
def test_beat_detection_on_generated_song(bpm):
    x, true = make_song(bpm, 20, offset=0.3, sr=22050, seed=bpm)
    g = detect_beats(x, 22050)
    assert g.bpm == pytest.approx(bpm, abs=0.3)
    inside = [t for t in g.times if true[0] <= t <= true[-1]]
    assert max(abs(true - t).min() for t in inside) < 0.02


def _renderer(grid=None, fps=30, size=(320, 180)):
    ls = parse_lyrics("[00:00.50]Hello *world*\n[00:02.50]Second line here\n[00:04.50]\n")
    return Renderer(ls, grid, size=size, fps=fps, fetch_font=False)  # Pillow's built-in font: works offline


def test_line_appears_at_its_timestamp_and_leaves():
    r = _renderer()
    diff = lambda t: int((np.abs(r.frame(t).astype(int) - r.background(t).astype(int)).max(axis=2) > 24).sum())
    assert diff(0.45) == 0  # before the line
    assert diff(0.5 + 1 / 30 + 0.2) > 50  # first frames after the timestamp
    assert diff(1.8) > 50
    assert diff(r.duration) == 0  # after the last line


def test_snap_moves_onset_onto_beat():
    grid = BeatGrid(bpm=120, offset=0.5, duration=6)
    ls = parse_lyrics("[00:00.56]Late line\n[00:02.00]\n")
    r = Renderer(ls, grid, size=(320, 180), fetch_font=False)
    assert r.timed[0].t_in == pytest.approx(0.5)


def test_frames_are_deterministic_and_even_size_required():
    a, b = _renderer().frame(1.0), _renderer().frame(1.0)
    assert a.shape == (180, 320, 3) and a.dtype == np.uint8 and (a == b).all()
    with pytest.raises(ValueError):
        _renderer(size=(321, 180))


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
def test_render_video_with_audio(tmp_path):
    x, _ = make_song(120, 6, 0.5, sr=22050)
    wav = tmp_path / "a.wav"
    write_wav(str(wav), x, 22050)
    r = _renderer(detect_beats(x, 22050), fps=15)
    out = tmp_path / "o.mp4"
    st = render_video(r, str(out), str(wav), preset="ultrafast")
    assert out.stat().st_size > 1000 and st["frames"] == round(r.duration * 15)
    probe = subprocess.run(["ffmpeg", "-i", str(out)], capture_output=True, text=True).stderr
    assert "Video: h264" in probe and "Audio: aac" in probe
