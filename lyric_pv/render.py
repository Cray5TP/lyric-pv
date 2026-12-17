"""Frame renderer: per-character in/out animation, beat-synced lines and a pulsing gradient background (Pillow + numpy)."""
from __future__ import annotations

import bisect
import math
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .beats import BeatGrid
from .fonts import find_font, load_font
from .lyrics import Line

IN, OUT = 0.22, 0.25  # seconds: a character's entry animation, a line's exit window
FADE_BG = 0.4  # background cross-fade after a line starts
PALETTES = [((20, 24, 52), (70, 34, 104)), ((10, 42, 56), (20, 100, 104)), ((52, 22, 34), (126, 54, 58)), ((26, 26, 32), (72, 74, 98))]
WHITE, ACCENT = (255, 255, 255), (255, 204, 51)


@dataclass
class Mask:
    a: np.ndarray  # uint8 alpha cropped to its non-empty box
    dx: float  # box centre minus sprite centre
    dy: float


def _crop(img: Image.Image, floor: int = 1) -> Mask:
    a = np.asarray(img)
    ys, xs = np.nonzero(a >= floor)
    if not len(ys):
        return Mask(np.zeros((1, 1), np.uint8), 0, 0)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    return Mask(np.ascontiguousarray(a[y0:y1, x0:x1]), (x0 + x1) / 2 - a.shape[1] / 2, (y0 + y1) / 2 - a.shape[0] / 2)


@dataclass
class Glyph:
    mask: Mask
    glow: Mask | None
    cx: float  # sprite centre on screen, before animation
    cy: float
    emph: bool
    order: int  # index among visible characters of the line (drives stagger)


@dataclass
class Timed:
    t_in: float
    t_out: float
    glyphs: list[Glyph]
    stagger: float
    palette: int


def _smooth(x: float) -> float:
    return x * x * (3 - 2 * x)


def _gradient(size: tuple[int, int], top: tuple, bottom: tuple) -> np.ndarray:
    w, h = size
    y = np.linspace(0, 1, h)[:, None, None]
    img = np.array(top)[None, None, :] * (1 - y) + np.array(bottom)[None, None, :] * y
    xx, yy = np.meshgrid(np.linspace(-1, 1, w), np.linspace(-1, 1, h))
    vig = 1.0 - 0.35 * np.clip((xx ** 2 + yy ** 2) / 2, 0, 1)  # darker corners
    return (img * vig[:, :, None]).astype(np.uint16)


class Renderer:
    def __init__(self, lines: list[Line], grid: BeatGrid | None = None, size: tuple[int, int] = (1920, 1080),
                 fps: float = 30, font: str | None = None, snap_ms: float = 120, lead_ms: float = 16, fetch_font: bool = True):
        self.w, self.h = size
        if self.w % 2 or self.h % 2:
            raise ValueError("size must be even (yuv420p)")
        self.fps, self.grid = fps, grid
        self.lead = lead_ms / 1000  # text animation runs this much early: its first frames are too faint to read as 'on the beat'
        self.font_path = find_font(font, fetch=fetch_font)
        self.beats = grid.times if grid else np.array([])
        self.timed = self._timeline(lines, snap_ms / 1000)
        self._starts = [t.t_in for t in self.timed]
        self._bg: dict[int, np.ndarray] = {}
        self._scaled: dict[tuple, np.ndarray] = {}

    # ---- setup -----------------------------------------------------------------
    def _timeline(self, lines: list[Line], tol: float) -> list[Timed]:
        out: list[Timed] = []
        for i, ln in enumerate(lines):
            t_in, t_out = ln.start, ln.end
            if self.grid:
                t_in, t_out = self.grid.snap(t_in, tol), self.grid.snap(t_out, tol)
            if out:
                out[-1].t_out = min(out[-1].t_out, t_in)  # lines never overlap
            t_out = max(t_out, t_in + 0.6)
            glyphs, n = self._layout(ln)
            stagger = min(0.03, max(0.0, (0.6 * (t_out - t_in) - IN) / max(n - 1, 1)))
            out.append(Timed(t_in, t_out, glyphs, stagger, i % len(PALETTES)))
        return out

    def _layout(self, ln: Line) -> tuple[list[Glyph], int]:
        maxw = self.w * 0.84
        size = int(self.h * 0.13)
        while True:
            font = load_font(self.font_path, size)
            rows, cur = [], []  # rows of (char index) lists, greedy word wrap
            words = []
            i = 0
            for word in ln.text.split(" "):
                words.append((i, i + len(word)))
                i += len(word) + 1
            for a, b in words:
                trial = cur + ([-1] if cur else []) + list(range(a, b))
                if cur and font.getlength("".join(ln.text[k] if k >= 0 else " " for k in trial)) > maxw:
                    rows.append(cur)
                    cur = list(range(a, b))
                else:
                    cur = trial
            rows.append(cur)
            fits = all(font.getlength("".join(ln.text[k] if k >= 0 else " " for k in r)) <= maxw for r in rows)
            if (fits and len(rows) <= 2) or size <= self.h * 0.05:
                break
            size = int(size * 0.92)
        asc, desc = font.getmetrics()
        pad = int(size * 0.3)
        sh = asc + desc + 2 * pad
        lead = size * 1.3
        glyphs, order = [], 0
        for r, row in enumerate(rows):
            text = "".join(ln.text[k] if k >= 0 else " " for k in row)
            x0 = (self.w - font.getlength(text)) / 2
            cy = self.h / 2 + (r - (len(rows) - 1) / 2) * lead
            for j, k in enumerate(row):
                if k < 0 or ln.text[k] == " ":
                    continue
                ch = ln.text[k]
                adv = font.getlength(text[: j + 1]) - font.getlength(text[:j])
                sw = int(math.ceil(adv)) + 2 * pad
                img = Image.new("L", (sw, sh), 0)
                ImageDraw.Draw(img).text((pad, pad), ch, font=font, fill=255)
                emph = bool(ln.emph[k]) if k < len(ln.emph) else False
                glow = _crop(img.filter(ImageFilter.GaussianBlur(size * 0.1)), 4) if emph else None
                glyphs.append(Glyph(_crop(img), glow, x0 + font.getlength(text[:j]) + adv / 2, cy, emph, order))
                order += 1
        return glyphs, order

    def _palette_bg(self, p: int) -> np.ndarray:
        if p not in self._bg:
            self._bg[p] = _gradient((self.w, self.h), *PALETTES[p])
        return self._bg[p]

    # ---- per-frame ---------------------------------------------------------------
    @property
    def duration(self) -> float:
        return (self.timed[-1].t_out if self.timed else 0.0) + 1.0

    def _active(self, t: float) -> int:
        return bisect.bisect_right(self._starts, t) - 1

    def pulse(self, t: float) -> float:
        if not len(self.beats):
            return 0.0
        k = int(np.searchsorted(self.beats, t, side="right")) - 1
        return math.exp(-(t - self.beats[k]) / 0.10) if k >= 0 else 0.0

    def background(self, t: float) -> np.ndarray:
        i = self._active(t)
        cur = self.timed[i].palette if i >= 0 else 0
        base = self._palette_bg(cur)
        if i > 0 and t - self.timed[i].t_in < FADE_BG:
            w = _smooth((t - self.timed[i].t_in) / FADE_BG)
            base = (self._palette_bg(self.timed[i - 1].palette) * (1 - w) + base * w).astype(np.uint16)
        g = int(256 * (1 + 0.35 * self.pulse(t)))
        return ((base * g) >> 8).astype(np.uint8)  # palette values <= 130, gain <= 1.35: no clipping needed

    def frame(self, t: float) -> np.ndarray:
        """RGB uint8 array (h, w, 3) for time t."""
        img = self.background(t)
        pulse = self.pulse(t)
        t += self.lead
        i = self._active(t)
        if i < 0 or t > self.timed[i].t_out:
            return img
        ln = self.timed[i]
        n = len(ln.glyphs)
        d = 0.2 * OUT / max(n - 1, 1)
        for g in ln.glyphs:
            u = (t - (ln.t_in + g.order * ln.stagger)) / IN
            if u <= 0:
                continue
            u = min(u, 1.0)
            v = min(max((t - (ln.t_out - OUT + g.order * d)) / (0.8 * OUT), 0.0), 1.0)
            alpha = _smooth(min(1.0, u * 3)) * (1 - v)
            if alpha <= 0.003:
                continue
            back = 1 + 2.70158 * (u - 1) ** 3 + 1.70158 * (u - 1) ** 2  # ease-out-back
            sc = (0.7 + 0.3 * back) * (1 - 0.15 * v)
            dy = (1 - back) * 0.4 * self.h * 0.2 - v * v * 0.25 * self.h * 0.2
            if g.emph:
                sc *= 1 + 0.1 * math.sin(math.pi * u) + 0.05 * pulse
                self._blit(img, g.glow, g.cx, g.cy + dy, sc, ACCENT, alpha * 0.7)
            self._blit(img, g.mask, g.cx, g.cy + dy, sc, ACCENT if g.emph else WHITE, alpha)
        p = (t - ln.t_in) / (ln.t_out - ln.t_in)  # progress bar along the bottom
        bw = int(0.84 * self.w * min(max(p, 0), 1))
        y0, x0 = int(self.h * 0.93), int(self.w * 0.08)
        if bw > 0:
            reg = img[y0: y0 + max(2, self.h // 180), x0: x0 + bw]
            reg[:] = (reg * 0.25 + np.array(ACCENT) * 0.75).astype(np.uint8)
        return img

    def _blit(self, img: np.ndarray, m: Mask, cx: float, cy: float, scale: float, color: tuple, alpha: float) -> None:
        mask = m.a
        if abs(scale - 1) > 0.01:
            key = (id(m), round(scale, 2))
            mask = self._scaled.get(key)
            if mask is None:
                h, w = m.a.shape
                mask = np.asarray(Image.fromarray(m.a).resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.BILINEAR))
                if len(self._scaled) > 4000:
                    self._scaled.clear()
                self._scaled[key] = mask
        h, w = mask.shape
        x0, y0 = int(cx + m.dx * scale - w / 2), int(cy + m.dy * scale - h / 2)
        X0, Y0, X1, Y1 = max(x0, 0), max(y0, 0), min(x0 + w, self.w), min(y0 + h, self.h)
        if X1 <= X0 or Y1 <= Y0:
            return
        reg = img[Y0:Y1, X0:X1]
        a = (mask[Y0 - y0: Y1 - y0, X0 - x0: X1 - x0].astype(np.int16) * int(alpha * 128)) >> 8  # 0..128 so the product fits int16
        cur = reg.astype(np.int16)
        reg[:] = cur + (((np.array(color, np.int16) - cur) * a[:, :, None]) >> 7)
