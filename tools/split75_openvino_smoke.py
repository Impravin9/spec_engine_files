#!/usr/bin/env python3
"""Generate real OpenVINO scene art and 75/25 plates for a GitHub Actions artifact."""
from __future__ import annotations

import argparse
import json
import shutil
import time
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
import sys

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline.split75 import render_plates


SCENES = [
    {
        "text": (
            "The RMS Titanic leaves Southampton in April 1912 as passengers gather "
            "on the upper decks, steam rising from its funnels above a busy Edwardian harbor."
        )
    },
    {
        "text": (
            "At night in the North Atlantic, Titanic's lookout spots a towering iceberg "
            "ahead of the illuminated ocean liner, with cold moonlight reflecting on the sea."
        )
    },
]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="split75-openvino-evidence")
    parser.add_argument("--model", default="echarlaix/stable-diffusion-v1-5-openvino")
    parser.add_argument("--model-cache", default="models/huggingface")
    parser.add_argument("--device", choices=("CPU", "GPU"), default="CPU")
    parser.add_argument("--steps", type=int, default=4)
    args = parser.parse_args()

    output = Path(args.out).resolve()
    if output.exists():
        shutil.rmtree(output)
    source_art = output / "source-art"
    plates = output / "plates"

    started = time.perf_counter()
    rendered = render_plates(
        SCENES,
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

    thumbs = []
    for path in rendered:
        with Image.open(path) as image:
            thumbs.append(image.convert("RGB").resize((640, 360), Image.Resampling.LANCZOS))
    contact = Image.new("RGB", (640, 360 * len(thumbs)), (239, 235, 222))
    for index, image in enumerate(thumbs):
        contact.paste(image, (0, index * 360))
    contact.save(output / "contact-sheet.jpg", quality=93, optimize=True)

    elapsed = time.perf_counter() - started
    report = {
        "model": args.model,
        "device": args.device,
        "steps": args.steps,
        "scene_count": len(SCENES),
        "generated_source_images": [str(p.relative_to(output)) for p in sorted(source_art.glob("scene_*.png"))],
        "composite_plates": [str(p.relative_to(output)) for p in rendered],
        "elapsed_seconds": round(elapsed, 2),
        "resolution": [1280, 720],
        "layout": {"story_art_percent": 75, "concept_card_percent": 25},
    }
    (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"[split75-openvino] generated {len(rendered)} AI scene plates in {elapsed:.1f}s -> {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
