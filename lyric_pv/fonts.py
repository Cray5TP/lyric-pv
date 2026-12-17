"""Font lookup. Default font is Inter (SIL OFL 1.1), downloaded at runtime and never bundled."""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from PIL import ImageFont

INTER_URL = "https://github.com/google/fonts/raw/main/ofl/inter/Inter%5Bopsz%2Cwght%5D.ttf"


def cache_dir() -> Path:
    return Path(os.environ.get("LYRIC_PV_CACHE", Path.home() / ".cache" / "lyric-pv"))


def _download(url: str, dest: Path) -> bool:
    import urllib.request
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        data = urllib.request.urlopen(url, timeout=60).read()
    except Exception:  # e.g. a TLS-inspecting proxy Python does not trust: curl uses the OS store
        if not shutil.which("curl"):
            return False
        r = subprocess.run(["curl", "-sSL", "-f", "-o", str(dest), url])
        return r.returncode == 0 and dest.exists() and dest.stat().st_size > 10_000
    dest.write_bytes(data)
    return True


def find_font(path: str | None = None, fetch: bool = True) -> str | None:
    """Explicit path > $LYRIC_PV_FONT > cached Inter > download Inter. None = Pillow's built-in font."""
    for cand in (path, os.environ.get("LYRIC_PV_FONT")):
        if cand:
            if not Path(cand).is_file():
                raise FileNotFoundError(f"font not found: {cand}")
            return cand
    cached = cache_dir() / "Inter.ttf"
    if cached.is_file():
        return str(cached)
    if fetch and _download(INTER_URL, cached):
        return str(cached)
    return None


def load_font(path: str | None, size: int, weight: int = 800) -> ImageFont.FreeTypeFont:
    if path is None:
        return ImageFont.load_default(size)
    font = ImageFont.truetype(path, size)
    try:  # variable fonts: pick the weight axis, leave other axes at their defaults
        axes = font.get_variation_axes()
        font.set_variation_by_axes([weight if a["name"] in (b"Weight", "Weight") else a["default"] for a in axes])
    except (OSError, AttributeError):
        pass  # static font
    return font
