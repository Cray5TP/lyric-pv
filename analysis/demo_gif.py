"""Make assets/demo.gif from real renderer frames (the bundled demo lyrics on a generated 120 BPM song).

    python analysis/demo_gif.py
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from lyric_pv import Renderer, detect_beats, parse_lyrics  # noqa: E402
from lyric_pv.synth import make_song  # noqa: E402

FPS, T0, T1 = 15, 2.0, 10.0
lines = parse_lyrics((ROOT / "examples" / "demo.lrc").read_text(encoding="utf-8"))
x, _ = make_song(120, 24, 0.5, sr=22050)
r = Renderer(lines, detect_beats(x, 22050), size=(640, 360), fps=FPS)
with tempfile.TemporaryDirectory() as tmp:
    for i in range(int((T1 - T0) * FPS)):
        Image.fromarray(r.frame(T0 + i / FPS)).save(f"{tmp}/f{i:04d}.png")
    out = ROOT / "assets" / "demo.gif"
    subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", f"{tmp}/f%04d.png",
                    "-vf", "split[a][b];[a]palettegen=max_colors=128:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4",
                    "-loop", "0", str(out)], check=True)
    print("wrote", out, out.stat().st_size // 1024, "KB")
