#!/usr/bin/env python3
"""Generate and audit 15 real OpenVINO scene images from the repository Titanic script."""
from __future__ import annotations

import argparse
import json
import math
import shutil
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageStat

ROOT = Path(__file__).resolve().parents[1]
import sys

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline.split75 import load_scenes, render_plates


def _font(size: int = 22):
    try:
        return ImageFont.truetype("arial.ttf", size)
    except OSError:
        return ImageFont.load_default()


def _image_metrics(path: Path) -> dict:
    with Image.open(path) as source:
        image = source.convert("RGB").resize((128, 128), Image.Resampling.LANCZOS)
    stat = ImageStat.Stat(image)
    colors = image.getcolors(maxcolors=128 * 128) or []
    histogram = image.histogram()
    entropy = 0.0
    for channel in range(3):
        values = histogram[channel * 256:(channel + 1) * 256]
        total = sum(values)
        for count in values:
            if count:
                probability = count / total
                entropy -= probability * math.log2(probability)
    channel_stddev = [round(value, 2) for value in stat.stddev]
    mean_stddev = sum(channel_stddev) / 3
    unique_colors = len(colors)
    flags = []
    if mean_stddev < 18:
        flags.append("very_low_pixel_variation")
    if unique_colors < 180:
        flags.append("very_low_color_diversity")
    if entropy / 3 < 3.0:
        flags.append("low_color_entropy")
    return {
        "mean_rgb": [round(value, 2) for value in stat.mean],
        "channel_stddev": channel_stddev,
        "mean_channel_stddev": round(mean_stddev, 2),
        "unique_colors_in_128px_sample": unique_colors,
        "mean_channel_entropy_bits": round(entropy / 3, 3),
        "flags": flags,
    }


def _contact_sheet(paths: list[Path], output: Path, *, composite: bool):
    columns = 3
    cell_w = 400
    cell_h = 270 if composite else 430
    rows = (len(paths) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * cell_w, rows * cell_h), (242, 239, 229))
    draw = ImageDraw.Draw(sheet)
    font = _font(21)
    for i, path in enumerate(paths):
        x = (i % columns) * cell_w
        y = (i // columns) * cell_h
        draw.text((x + 12, y + 8), f"SCENE {i + 1:02d}", fill=(30, 34, 33), font=font)
        with Image.open(path) as source:
            image = source.convert("RGB")
        if composite:
            image.thumbnail((cell_w - 16, cell_h - 48), Image.Resampling.LANCZOS)
            px = x + (cell_w - image.width) // 2
            py = y + 40
        else:
            image.thumbnail((cell_w - 24, cell_h - 48), Image.Resampling.LANCZOS)
            px = x + (cell_w - image.width) // 2
            py = y + 40
        sheet.paste(image, (px, py))
    sheet.save(output, quality=94, optimize=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--script", default=str(ROOT / "myscript.txt"))
    parser.add_argument("--max-scenes", type=int, default=15)
    parser.add_argument("--out", default="split75-openvino-evidence")
    parser.add_argument("--model", default="echarlaix/stable-diffusion-v1-5-openvino")
    parser.add_argument("--model-cache", default="models/huggingface")
    parser.add_argument("--device", choices=("CPU", "GPU"), default="CPU")
    parser.add_argument("--steps", type=int, default=12)
    args = parser.parse_args()

    if args.max_scenes < 1:
        parser.error("--max-scenes must be positive.")
    script = Path(args.script).expanduser().resolve()
    if not script.is_file():
        parser.error(f"Script not found: {script}")

    all_scenes = load_scenes(script)
    scenes = all_scenes[:args.max_scenes]
    if not scenes:
        parser.error("The script did not produce any scenes.")

    output = Path(args.out).resolve()
    if output.exists():
        shutil.rmtree(output)
    source_art = output / "source-art"
    plates = output / "plates"

    print(
        f"[split75-openvino] source={script.name} parsed_scenes={len(all_scenes)} "
        f"generating={len(scenes)} steps={args.steps}",
        flush=True,
    )
    for index, scene in enumerate(scenes, start=1):
        print(f"[split75-openvino] input scene {index:02d}: {scene['text'][:180]}", flush=True)

    started = time.perf_counter()
    rendered = render_plates(
        scenes,
        source_art,
        plates,
        width=1280,
        height=720,
        model=args.model,
        model_cache_dir=args.model_cache,
        device=args.device,
        steps=args.steps,
        log=print,
    )

    source_images = [source_art / f"scene_{index:03d}.png" for index in range(1, len(scenes) + 1)]
    source_images = [path for path in source_images if path.is_file()]
    _contact_sheet(source_images, output / "source-contact-sheet.jpg", composite=False)
    _contact_sheet(rendered, output / "composite-contact-sheet.jpg", composite=True)

    scene_metrics = []
    for index, scene in enumerate(scenes, start=1):
        source_image = source_art / f"scene_{index:03d}.png"
        metrics = _image_metrics(source_image) if source_image.is_file() else {"flags": ["missing_image"]}
        scene_metrics.append({
            "scene": index,
            "narration": scene["text"],
            "source_image": str(source_image.relative_to(output)) if source_image.is_file() else None,
            "composite_plate": str(rendered[index - 1].relative_to(output)),
            "visual_metrics": metrics,
        })
        if metrics.get("flags"):
            print(f"[visual-audit] scene {index:02d}: FLAGS={metrics['flags']}", flush=True)
        else:
            print(
                f"[visual-audit] scene {index:02d}: varied image "
                f"(stddev={metrics['mean_channel_stddev']}, "
                f"colors={metrics['unique_colors_in_128px_sample']})",
                flush=True,
            )

    elapsed = time.perf_counter() - started
    report = {
        "script": script.name,
        "model": args.model,
        "device": args.device,
        "steps": args.steps,
        "parsed_scene_count": len(all_scenes),
        "generated_scene_count": len(scenes),
        "generated_source_images": [str(p.relative_to(output)) for p in source_images],
        "composite_plates": [str(p.relative_to(output)) for p in rendered],
        "elapsed_seconds": round(elapsed, 2),
        "resolution": [1280, 720],
        "layout": {"story_art_percent": 75, "concept_card_percent": 25},
        "visual_audit": {
            "scene_count": len(scene_metrics),
            "flagged_scene_count": sum(bool(item["visual_metrics"].get("flags")) for item in scene_metrics),
            "scenes": scene_metrics,
        },
    }
    (output / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        f"[split75-openvino] generated {len(rendered)} actual script scenes "
        f"in {elapsed:.1f}s -> {output}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
