"""Generated test songs: drums + a chord pad, constant tempo, known beat times. No audio files involved."""
from __future__ import annotations

import wave

import numpy as np

CHORDS = [(261.63, 329.63, 392.0), (196.0, 246.94, 293.66), (220.0, 261.63, 329.63), (174.61, 220.0, 261.63)]  # C G Am F


def _add(buf: np.ndarray, t: float, snd: np.ndarray, sr: int) -> None:
    i = int(round(t * sr))
    if 0 <= i < len(buf):
        buf[i:i + len(snd)] += snd[: len(buf) - i]


def make_song(bpm: float, seconds: float, offset: float = 0.4, sr: int = 22050, seed: int = 0) -> tuple[np.ndarray, np.ndarray]:
    """Returns (mono float32 audio, true beat times). Kick on every beat, snare on 2 and 4, hats on 8ths."""
    rng = np.random.default_rng(seed)
    n = int(seconds * sr)
    out = np.zeros(n, np.float32)
    beat = 60 / bpm
    tk = np.arange(int(0.25 * sr)) / sr
    kick = np.sin(2 * np.pi * (55 * tk + 90 * (1 - np.exp(-tk * 30)) / 30)) * np.exp(-tk * 18) * 0.9
    tn = np.arange(int(0.18 * sr)) / sr
    snare = rng.standard_normal(len(tn)) * np.exp(-tn * 25) * 0.5
    hat = rng.standard_normal(int(0.04 * sr)) * np.exp(-np.arange(int(0.04 * sr)) / sr * 120) * 0.12
    beats = np.arange(offset, seconds - 0.3, beat)
    for k, t in enumerate(beats):
        _add(out, t, kick, sr)
        if k % 4 in (1, 3):
            _add(out, t, snare, sr)
        _add(out, t, hat, sr)
        _add(out, t + beat / 2, hat, sr)
    tt = np.arange(n) / sr
    bar = np.clip(((tt - offset) // (4 * beat)).astype(int), 0, None) % 4
    pad = np.zeros(n)
    for i, ch in enumerate(CHORDS):
        pad += (bar == i) * sum(np.sin(2 * np.pi * f * tt) for f in ch)
    out += (pad * 0.05 * (tt > offset)).astype(np.float32)
    return np.clip(out, -1, 1), beats


def write_wav(path: str, x: np.ndarray, sr: int) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
