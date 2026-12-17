"""Constant-tempo beat grid from audio, numpy only: spectral-flux onsets, tempo/phase search, linear refit."""
from __future__ import annotations

import shutil
import subprocess
import wave
from dataclasses import dataclass

import numpy as np

N_FFT = 1024
HOP_SEC = 0.010
# An onset shows up in the first STFT frame whose window reaches it, i.e. near the END of the window.
# Measured on generated songs (analysis/evaluate.py); a property of the window, not of any song.
FRAME_LAG = 0.75


@dataclass
class BeatGrid:
    bpm: float
    offset: float  # time of beat 0 (seconds)
    duration: float

    @property
    def period(self) -> float:
        return 60.0 / self.bpm

    @property
    def times(self) -> np.ndarray:
        return np.arange(self.offset % self.period, self.duration, self.period)

    def nearest(self, t: float) -> float:
        k = round((t - self.offset) / self.period)
        return self.offset + k * self.period

    def snap(self, t: float, tol: float = 0.12) -> float:
        """Move t to the nearest beat if it is within tol seconds, else leave it."""
        b = self.nearest(t)
        return b if abs(b - t) <= tol else t


def load_audio(path: str, max_sr: int = 44100) -> tuple[np.ndarray, int]:
    """Mono float32 samples. 16-bit WAV is read directly; anything else goes through ffmpeg."""
    try:
        with wave.open(str(path), "rb") as w:
            if w.getsampwidth() == 2:
                sr, ch = w.getframerate(), w.getnchannels()
                x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32768
                return x.reshape(-1, ch).mean(axis=1), sr
    except (wave.Error, EOFError):
        pass
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg is needed to read non-WAV audio")
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(max_sr), "-f", "f32le", "-"],
                       capture_output=True)
    if r.returncode or not r.stdout:
        raise RuntimeError("ffmpeg could not decode audio: " + r.stderr.decode(errors="replace")[-300:])
    return np.frombuffer(r.stdout, "<f4").copy(), max_sr


def onset_envelope(x: np.ndarray, sr: int) -> tuple[np.ndarray, float]:
    """Half-wave rectified spectral flux (log-compressed), one value per HOP_SEC. Returns (env, hop in s)."""
    hop = int(round(sr * HOP_SEC))
    n = (len(x) - N_FFT) // hop + 1
    if n < 8:
        raise ValueError("audio too short for beat detection")
    idx = np.arange(N_FFT)[None, :] + hop * np.arange(n)[:, None]
    mag = np.abs(np.fft.rfft(x[idx] * np.hanning(N_FFT), axis=1))
    lg = np.log1p(100 * mag)
    flux = np.concatenate([np.zeros((1, lg.shape[1])), np.maximum(lg[1:] - lg[:-1], 0)])
    freqs = np.fft.rfftfreq(N_FFT, 1 / sr)
    env = np.zeros(n)
    for lo, hi, wt in ((0, 200, 2.0), (200, 2000, 1.0), (2000, 1e9, 1.0)):  # per band, so broadband hats cannot drown the kick
        band = flux[:, (freqs >= lo) & (freqs < hi)].sum(axis=1)
        env += wt * band / (np.percentile(band, 98) + 1e-9)
    env = np.maximum(env - np.convolve(env, np.ones(50) / 50, "same"), 0)  # drop slow baseline
    return env / (env.max() + 1e-9), hop / sr


def detect_beats(x: np.ndarray, sr: int, bpm_range: tuple[float, float] = (70, 180)) -> BeatGrid:
    env, hop = onset_envelope(x, sr)
    n = len(env)
    envm = np.max([np.roll(env, k) for k in range(-2, 3)], axis=0)  # peak within +-2 frames: onsets are 1-2 frames wide
    scores = []
    for bpm in np.arange(bpm_range[0], bpm_range[1] + 0.01, 0.25):
        p = 60 / bpm / hop  # period in frames
        ph = np.arange(0, p, 1.0)
        k = np.arange(int((n - p) / p))
        pos = ph[:, None] + p * k[None, :]
        lo = pos.astype(int)
        fr = pos - lo
        s = (env[lo] * (1 - fr) + env[lo + 1] * fr).sum(axis=1)
        scores.append((s.max(), bpm, ph[s.argmax()]))
    top = max(s[0] for s in scores)
    best = next(s for s in scores if s[0] >= 0.95 * top)  # lowest tempo among near-ties: avoids double-time picks
    while best[1] / 2 >= bpm_range[0]:  # alternating strong/weak pulses (kick, hat, kick, ...) mean the real beat is half this
        p = 60 / best[1] / hop
        pos = np.round(best[2] + p * np.arange(int((n - p) / p))).astype(int)
        even, odd = envm[pos[0::2]].sum(), envm[pos[1::2]].sum()
        if min(even, odd) > 0.6 * max(even, odd):
            break
        best = (best[0], best[1] / 2, best[2] + (p if odd > even else 0))
    _, bpm, phase = best
    period, t0 = 60 / bpm, phase * hop
    for _ in range(2):  # refit: find the envelope peak near each predicted beat, then fit a line through them
        pred = np.arange(t0, (n - 2) * hop, period)
        pk, ks = [], []
        for k, t in enumerate(pred):
            c, w = int(round(t / hop)), int(0.05 / hop)
            seg = env[max(c - w, 0): c + w + 1]
            if len(seg) and seg.max() > 0.25:
                pk.append((max(c - w, 0) + int(seg.argmax())) * hop)
                ks.append(k)
        if len(pk) < 4:
            break
        slope, icpt = np.polyfit(ks, pk, 1)
        period, t0 = slope, icpt
    bpm = 60 / period
    off = t0 + FRAME_LAG * N_FFT / sr
    return BeatGrid(bpm=float(bpm), offset=float(off), duration=len(x) / sr)
