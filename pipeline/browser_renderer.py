"""Deterministic browser frame renderer: Playwright/Chromium Canvas -> PNG frames -> FFmpeg (parallel chunks)."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "web_renderer"


def _workers(total: int) -> int:
    cap = min(8, os.cpu_count() or 1)
    want = int(os.environ.get("CINEMA_WORKERS", cap))
    return max(1, min(want, cap, max(1, total // 48)))


def render_video(shotplan, video, *, ffmpeg, width, height, output_width, output_height, fps, log=print, watermark=None):
    node = shutil.which("node")
    if not node:
        raise RuntimeError("Node.js is required for the browser renderer (https://nodejs.org). Or use --renderer pillow.")
    if not (WEB / "node_modules" / "playwright").is_dir():
        raise RuntimeError("Browser renderer not installed. Run:\n  npm install --prefix web_renderer\n"
                           "  npx --prefix web_renderer playwright install chromium")
    shotplan, video = Path(shotplan).resolve(), Path(video).resolve()
    plan = json.loads(Path(shotplan).read_text(encoding="utf-8"))
    last = plan["shots"][-1]
    total = last["frame_start"] + last["frames"]
    n = _workers(total)
    step = -(-total // n)
    ranges = [(a, min(total, a + step)) for a in range(0, total, step)]
    tmp = Path(tempfile.mkdtemp(prefix="frames_", dir=str(Path(video).parent)))
    try:
        procs = []
        for k, (a, b) in enumerate(ranges):
            part = tmp / f"part_{k:02d}.mp4"
            cmd = [node, str(WEB / "render.js"), str(shotplan), str(part), str(a), str(b), str(width), str(height),
                   str(output_width), str(output_height), str(fps), ffmpeg]
            env = {**os.environ, **({"CINEMA_WATERMARK": str(Path(watermark).resolve())} if watermark else {})}
            procs.append((part, subprocess.Popen(cmd, cwd=str(WEB), env=env)))
        log(f"[browser] {total} frames on {len(procs)} worker(s)")
        bad = [p.args[2] for _, p in procs if p.wait() != 0]
        if bad:
            raise RuntimeError("browser render failed (is Chromium installed? npx --prefix web_renderer playwright install chromium)")
        lst = tmp / "list.txt"
        lst.write_text("".join(f"file '{p.as_posix()}'\n" for p, _ in procs), encoding="utf-8")
        r = subprocess.run([ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(video)],
                           capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError("ffmpeg concat failed: " + r.stderr[-400:])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
