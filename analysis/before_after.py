"""Write the two real frames used in assets/before-after.png (a plain static lyric frame and a lyric-pv frame of the same line).

    python analysis/before_after.py
"""
import pathlib
import sys

import numpy as np
from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from lyric_pv import Renderer, detect_beats, parse_lyrics  # noqa: E402
from lyric_pv.fonts import find_font, load_font  # noqa: E402
from lyric_pv.synth import make_song  # noqa: E402

OUT = ROOT / "assets" / "src"
LINE = 1  # "Every step keeps *time* with the beat"
W, H = 1280, 720

lines = parse_lyrics((ROOT / "examples" / "demo.lrc").read_text(encoding="utf-8"))
x, _ = make_song(120, 24, 0.5, sr=22050)
r = Renderer(lines, detect_beats(x, 22050), size=(W, H), fps=30)
t = r.timed[LINE].t_in + 0.6
Image.fromarray(r.frame(t)).save(OUT / "ba_after.png")

img = Image.new("RGB", (W, H), (0, 0, 0))  # what a basic subtitle burn-in looks like: white text on black, whole line at once
font = load_font(find_font(), 64, 500)
text = lines[LINE].text
d = ImageDraw.Draw(img)
d.text(((W - font.getlength(text)) / 2, H / 2 - 40), text, font=font, fill=(255, 255, 255))
img.save(OUT / "ba_before.png")
print("wrote ba_before.png, ba_after.png; after-frame at t =", round(t, 3), "s")
