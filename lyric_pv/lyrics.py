"""Lyric file parsing: LRC (`[mm:ss.xx]text`) or simple TSV (`start<TAB>end<TAB>text`, end optional)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

LRC = re.compile(r"^\[(\d+):(\d+(?:\.\d+)?)\](.*)$")
DEFAULT_LEN = 4.0  # seconds a last line stays up when nothing says otherwise


@dataclass
class Line:
    start: float
    end: float
    text: str  # plain text, markers removed
    emph: list[bool] = field(default_factory=list)  # per character of `text`: inside *...*


def split_emphasis(raw: str) -> tuple[str, list[bool]]:
    """`Turn it *up*` -> ("Turn it up", [False]*8 + [True]*2)."""
    text, emph, on = [], [], False
    for ch in raw:
        if ch == "*":
            on = not on
        else:
            text.append(ch)
            emph.append(on)
    return "".join(text), emph


def parse_lyrics(src: str) -> list[Line]:
    """Parse LRC or TSV text. An empty LRC line (`[00:20.00]`) ends the previous line there."""
    rows: list[tuple[float, float | None, str]] = []
    for raw in src.splitlines():
        raw = raw.strip()
        if not raw or raw.startswith("#"):
            continue
        m = LRC.match(raw)
        if m:
            rows.append((int(m[1]) * 60 + float(m[2]), None, m[3].strip()))
            continue
        parts = raw.split("\t")
        try:
            if len(parts) >= 3:
                rows.append((float(parts[0]), float(parts[1]), parts[2].strip()))
            elif len(parts) == 2:
                rows.append((float(parts[0]), None, parts[1].strip()))
            else:
                raise ValueError
        except ValueError:
            raise ValueError(f"cannot parse lyric line: {raw!r}") from None
    rows.sort(key=lambda r: r[0])
    lines: list[Line] = []
    for i, (start, end, raw) in enumerate(rows):
        nxt = rows[i + 1][0] if i + 1 < len(rows) else None
        if end is None:
            end = nxt if nxt is not None else start + DEFAULT_LEN
        if nxt is not None:
            end = min(end, nxt)
        if not raw:
            continue  # end marker only
        text, emph = split_emphasis(raw)
        if end <= start:
            raise ValueError(f"line at {start}s has no duration: {raw!r}")
        lines.append(Line(start, end, text, emph))
    return lines
