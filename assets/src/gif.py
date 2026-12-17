"""Renders animated HTML (a page that defines render(t)) to an optimized GIF via ffmpeg. Names ending in .ko use page.html#ko."""
import pathlib
import shutil
import subprocess
import sys
import tempfile

from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).parent
GIFS = {"terminal": (960, 600, 16.0)}
FPS = 15
FFMPEG = shutil.which("ffmpeg") or "ffmpeg"


def make(name):
    base, _, lang = name.partition(".")
    w, h, dur = GIFS[base]
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
        page.goto((HERE / f"{base}.html").as_uri() + ("#ko" if lang else ""))
        page.wait_for_load_state("networkidle")
        page.evaluate("document.fonts.ready")
        for i in range(int(dur * FPS)):
            page.evaluate(f"render({i / FPS})")
            page.screenshot(path=f"{tmp}/f{i:04d}.png")
        b.close()
        out = HERE.parent / f"{name}.gif"
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", f"{tmp}/f%04d.png",
                        "-vf", "split[a][b];[a]palettegen=max_colors=192:stats_mode=diff[p];[b][p]paletteuse=dither=sierra2_4a:diff_mode=rectangle",
                        "-loop", "0", str(out)], check=True)
        print("wrote", out, out.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    for n in sys.argv[1:] or ["terminal"]:
        make(n)
