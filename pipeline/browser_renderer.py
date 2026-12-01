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
    local_playwright = WEB / "node_modules" / "playwright"
    env_extra = {}
    if not local_playwright.is_dir():
        candidates = [
            os.environ.get("PLAYWRIGHT_MODULES"),
            os.environ.get("PLAYWRIGHT_PACKAGE"),
            str(Path.home() / "Documents" / "spec_engine_files" / "spec_engine_files_fixed" / "web_renderer" / "node_modules" / "playwright"),
            str(Path.home() / "Documents" / "spec_engine_files" / "node_modules" / "playwright"),
        ]
        package = None
        for candidate in candidates:
            if not candidate:
                continue
            candidate_path = Path(candidate).expanduser()
            if (candidate_path / "package.json").is_file():
                package = candidate_path
                break
            if (candidate_path / "playwright" / "package.json").is_file():
                package = candidate_path / "playwright"
                break
        if package is None:
            raise RuntimeError("Playwright package not found. Set PLAYWRIGHT_MODULES to the existing node_modules\\playwright folder; Chromium will be reused from the same Windows user cache.")
        env_extra["NODE_PATH"] = os.pathsep.join(filter(None, [str(package.parent), os.environ.get("NODE_PATH", "")]))
        log(f"[browser] reusing Playwright package: {package}")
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
            env = {**os.environ, **env_extra, **({"CINEMA_WATERMARK": str(Path(watermark).resolve())} if watermark else {})}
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
