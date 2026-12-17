"""Renders the README images (English + Korean twin) from the HTML files here.

    python assets/src/render.py            # all stills; names ending in .ko use page.html#ko
Numbers come from analysis/results.json (python analysis/evaluate.py) via data.js.
"""
import json
import pathlib
import sys

from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).parent
OUT = HERE.parent
SIZES = {"hero": (1280, 640), "results": (1280, 720), "before-after": (1280, 540)}


def write_data():
    res = json.loads((HERE.parent.parent / "analysis" / "results.json").read_text())
    s30, s60 = res["beat_sync"]["30fps"], res["beat_sync"]["60fps"]
    r = lambda v: round(v, 1)
    det = s60["detection"]
    d = dict(songs=len(det), lines=s60["lines"], fps=60, off=r(s60["snap_off"]["mean_abs_ms"]), on=r(s60["snap_on"]["mean_abs_ms"]),
             groups=[dict(label="30 fps",kind="mean", off=r(s30["snap_off"]["mean_abs_ms"]), on=r(s30["snap_on"]["mean_abs_ms"])),
                     dict(label="30 fps",kind="p95", off=r(s30["snap_off"]["p95_abs_ms"]), on=r(s30["snap_on"]["p95_abs_ms"])),
                     dict(label="60 fps",kind="mean", off=r(s60["snap_off"]["mean_abs_ms"]), on=r(s60["snap_on"]["mean_abs_ms"])),
                     dict(label="60 fps",kind="p95", off=r(s60["snap_off"]["p95_abs_ms"]), on=r(s60["snap_on"]["p95_abs_ms"]))],
             fps1080=round(res["speed"]["1080p"]["with_x264_fps"]), fps720=round(res["speed"]["720p"]["with_x264_fps"]),
             bpm_err=round(max(abs(c["bpm_detected"] - c["bpm_true"]) for c in det), 2),
             beat_ms=r(sum(c["beat_pos_mean_abs_ms"] for c in det) / len(det)), q30=33.3, q60=16.7)
    (HERE / "data.js").write_text("const D=" + json.dumps(d) + ";")
    print(d)


def shoot(page, name, w, h):
    base, _, lang = name.partition(".")
    page.set_viewport_size({"width": w, "height": h})
    page.goto("about:blank")  # a hash-only change would not reload the page
    page.goto((HERE / f"{base}.html").as_uri() + ("#ko" if lang else ""))
    page.wait_for_load_state("networkidle")
    page.evaluate("document.fonts.ready")
    page.screenshot(path=str(OUT / f"{name}.png"), clip={"x": 0, "y": 0, "width": w, "height": h})
    print("wrote", OUT / f"{name}.png")


if __name__ == "__main__":
    write_data()
    names = sys.argv[1:] or [n + s for n in SIZES for s in ("", ".ko")]
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(device_scale_factor=2)
        for n in names:
            shoot(page, n, *SIZES[n.split(".")[0]])
        b.close()
