#!/usr/bin/env python3
"""Story-driven documentary pipeline CLI.  python cinematic_pipeline.py script.txt out.mp4 [--resolution 720p]"""
import argparse
import sys

from pipeline.orchestrator import RES, run


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("script"); ap.add_argument("output")
    ap.add_argument("--plan"); ap.add_argument("--resolution", choices=list(RES), default="720p")
    ap.add_argument("--renderer", choices=("browser", "pillow"), default="browser", help="Deterministic frame renderer.")
    ap.add_argument("--max-scenes", type=int); ap.add_argument("--silent", action="store_true")
    ap.add_argument("--no-tts", action="store_true"); ap.add_argument("--voice", default="en-US-AndrewMultilingualNeural")
    ap.add_argument("--rate", default="+0%"); ap.add_argument("--workdir"); ap.add_argument("--nomusic", action="store_true")
    ap.add_argument("--musicvol", type=float, default=.12); ap.add_argument("--media", default="media")
    ap.add_argument("--split75", action="store_true", help="Generate original scene art locally with OpenVINO and compose 75/25 cinematic plates.")
    ap.add_argument("--split75-art", help="Optional folder with reusable source images; otherwise cache generated images in cinema_work/.")
    ap.add_argument("--split75-steps", type=int, default=12, help="Local OpenVINO inference steps per missing scene image (4-30).")
    ap.add_argument("--seed", type=int, help="Fix theme_seed (default: random per run)")
    ap.add_argument("--look", choices=("canva", "classic", "cinematic", "archive"), default="archive"); ap.add_argument("--whisper-model", default="base"); ap.add_argument("--history", help="history.json path")
    ap.add_argument("--neural-images", action="store_true", help="Generate scene keyframes with local Stable Diffusion + Intel OpenVINO.")
    ap.add_argument("--neural-model", default="echarlaix/stable-diffusion-v1-5-openvino", help="Hugging Face model ID or local OpenVINO model folder.")
    ap.add_argument("--neural-device", choices=("CPU", "GPU"), default="CPU")
    ap.add_argument("--neural-steps", type=int, default=16)
    ap.add_argument("--neural-cache", default="cinema_work/neural_assets")
    ap.add_argument("--model-cache", default="models/huggingface")
    ap.add_argument("--captions", action="store_true", help="Draw on-screen captions and add a subtitle track.")
    ap.add_argument("--watermark", help="PNG logo drawn bottom-right on every frame.")
    ap.add_argument("--spec", action="store_true", help="Generate a per-script master spec and apply unique cast styles (browser renderer).")
    ap.add_argument("--spec-registry", help="Registry file that keeps cast looks unique across scripts (default cinema_work/spec_registry.json).")
    a = ap.parse_args(argv)
    try:
        run(a.script, a.output, plan_path=a.plan, resolution=a.resolution, max_scenes=a.max_scenes, silent=a.silent,
            tts=not a.no_tts, voice=a.voice, rate=a.rate, workdir=a.workdir, nomusic=a.nomusic, musicvol=a.musicvol, media=a.media,
            seed=a.seed, whisper_model=a.whisper_model, history=a.history, look=a.look,
            neural_images=a.neural_images, neural_cache_dir=a.neural_cache, neural_model=a.neural_model,
            neural_device=a.neural_device, neural_steps=a.neural_steps, model_cache_dir=a.model_cache, renderer=a.renderer,
            spec=a.spec, spec_registry=a.spec_registry, captions=a.captions, watermark=a.watermark,
            split75=a.split75, split75_art=a.split75_art, split75_steps=a.split75_steps)
    except (RuntimeError, ValueError, FileNotFoundError) as exc:
        print(f"[cinematic] ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
