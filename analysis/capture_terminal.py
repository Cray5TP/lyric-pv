"""Run the README commands for real and store their output for assets/src/terminal.html (writes assets/src/term.js).

    python analysis/capture_terminal.py
"""
import json
import os
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
CMDS = ["python -m lyric_pv demo -o demo.mp4 --size 1280x720",
        "python -m lyric_pv beats demo.wav -n 4",
        "python -m pytest tests -q"]
env = dict(os.environ, PYTHONPATH=str(ROOT), PYTHONIOENCODING="utf-8")
rows = []
with tempfile.TemporaryDirectory() as tmp:
    for c in CMDS:
        cwd = str(ROOT) if "pytest" in c else tmp
        r = subprocess.run([sys.executable if w == "python" else w for w in c.split()], cwd=cwd, env=env,
                           capture_output=True, text=True, encoding="utf-8")
        out = (r.stdout + r.stderr).strip().replace(tmp, ".")
        rows.append(["cmd", c])
        rows.append(["out", out])
        print(c, "->", out.splitlines()[-1])
(ROOT / "assets" / "src" / "term.js").write_text("const L=" + json.dumps(rows) + ";", encoding="utf-8")
