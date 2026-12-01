"""Headless Chromium renderer for the Spec Engine's deterministic Canvas stage."""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path
from typing import Callable


def render_video(
    shotplan_path: str | Path,
    output_path: str | Path,
    *,
    ffmpeg: str,
    width: int,
    height: int,
    output_width: int,
    output_height: int,
    fps: int,
    log: Callable[[str], None] = print,
) -> Path:
    plan_path = Path(shotplan_path).resolve()
    output = Path(output_path).resolve()
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    shots = plan.get("shots") or []
    if not shots:
        raise ValueError("Browser renderer received an empty shot plan.")
    frame_count = max(int(s.get("frame_start", 0)) + int(s.get("frames", 0)) for s in shots)
    if frame_count < 1:
        raise ValueError("Browser renderer received no frames.")

    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError(
            "Browser rendering requires Playwright. Install with: "
            "python -m pip install playwright && python -m playwright install chromium"
        ) from exc

    stage_path = plan_path.parent.parent.parent / "web_renderer" / "stage.js"
    if not stage_path.is_file():
        # The normal production workspace is cinema_work/<script_hash>/.
        stage_path = Path(__file__).resolve().parents[1] / "web_renderer" / "stage.js"
    if not stage_path.is_file():
        raise FileNotFoundError(f"Canvas stage source is missing: {stage_path}")
    stage_js = stage_path.read_text(encoding="utf-8")
    html = (
        '<!doctype html><html><head><meta charset="utf-8">'
        '<style>html,body{margin:0;padding:0;background:#000}canvas{display:block}</style>'
        '</head><body><canvas id="stage"></canvas><script>'
        + stage_js
        + '</script></body></html>'
    )

    cmd = [
        str(ffmpeg), "-hide_banner", "-loglevel", "error", "-y",
        "-f", "image2pipe", "-vcodec", "png", "-framerate", str(fps), "-i", "pipe:0",
    ]
    if (output_width, output_height) != (width, height):
        cmd += ["-vf", f"scale={output_width}:{output_height}:flags=lanczos"]
    cmd += [
        "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output),
    ]

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryFile() as errlog:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=errlog)
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
                page.set_content(html, wait_until="load")
                page.evaluate(
                    "args => window.initializeStage(args.shots,args.width,args.height,args.fps,args.production)",
                    {"shots": shots, "width": width, "height": height,
                     "fps": fps, "production": plan.get("production_id", "spec-engine")},
                )
                canvas = page.locator("#stage")
                for frame in range(frame_count):
                    page.evaluate("f => window.setFrame(f)", frame)
                    proc.stdin.write(canvas.screenshot(type="png"))
                    if frame and frame % max(fps * 10, 1) == 0:
                        log(f"[browser] rendered {frame}/{frame_count} frames")
                browser.close()
            proc.stdin.close()
            code = proc.wait()
        except Exception:
            if proc.stdin and not proc.stdin.closed:
                proc.stdin.close()
            proc.kill()
            proc.wait()
            raise
        if code:
            errlog.seek(0)
            detail = errlog.read().decode("utf-8", errors="replace")[-3000:]
            raise RuntimeError(f"FFmpeg browser encode failed (exit {code}): {detail}")
    if not output.is_file() or output.stat().st_size == 0:
        raise RuntimeError("Browser renderer completed without producing an MP4.")
    log(f"[browser] encoded {frame_count} frames -> {output}")
    return output
