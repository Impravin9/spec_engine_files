#!/usr/bin/env python3
"""Create three standalone, full-frame Titanic scene images with the cached local OpenVINO model.

This is a visual-quality preview: no storyboard sidebar, contact sheet, labels, or 75/25
composite. Each output is an independent 16:9 image.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image

from pipeline.split75 import cover, generate_missing_art

SCENES = [
    {
        "name": "01_titanic_at_sea",
        "text": (
            "RMS Titanic, unmistakable four tall buff funnels, elegant white hull and black upper decks, "
            "steaming across a deep cobalt-blue North Atlantic beneath a luminous sunrise, distant icy horizon, "
            "towering ocean liner seen from low water-level wide angle, dramatic golden rim light, "
            "intricate Edwardian ship details, rich saturated blue and gold palette, premium cinematic "
            "historical film concept art, painterly realism, atmospheric depth"
        ),
    },
    {
        "name": "02_iceberg_collision",
        "text": (
            "RMS Titanic at night, enormous white iceberg scraping along the starboard side, "
            "four funnels silhouetted against a cold moonlit sky, black-blue glassy North Atlantic, "
            "small fragments of ice beside the hull, tense wide cinematic composition from sea level, "
            "ship windows glowing warm amber against icy cyan moonlight, highly detailed historical "
            "cinematic matte painting, vivid controlled color, realistic scale and atmosphere"
        ),
    },
    {
        "name": "03_final_sinking",
        "text": (
            "RMS Titanic in her final moments, bow submerged deep beneath the black Atlantic, "
            "stern rising steeply into the night sky, tiny lifeboats in the foreground, hundreds of "
            "warm illuminated windows, cold deep-navy ocean and brilliant moonlit clouds, immense "
            "tragic scale, dramatic low wide-angle composition, intricate ship architecture, "
            "powerful cinematic historical illustration, luminous contrast, detailed painterly realism"
        ),
    },
]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-cache", required=True)
    parser.add_argument("--device", choices=("CPU", "GPU"), default="CPU")
    parser.add_argument("--steps", type=int, default=20)
    parser.add_argument("--out", default="titanic-three-scene-preview")
    args = parser.parse_args()

    output = Path(args.out).resolve()
    raw_dir = output / "raw"
    final_dir = output / "standalone-16x9"
    final_dir.mkdir(parents=True, exist_ok=True)

    print("[visual-preview] generating three deliberately distinct Titanic story moments", flush=True)
    raw_paths = generate_missing_art(
        [scene["text"] for scene in SCENES],
        raw_dir,
        model="echarlaix/stable-diffusion-v1-5-openvino",
        device=args.device,
        steps=args.steps,
        model_cache_dir=args.model_cache,
        log=print,
    )

    for index, scene in enumerate(SCENES, start=1):
        source = raw_dir / f"scene_{index:03d}.png"
        if not source.is_file():
            raise RuntimeError(f"Expected generated image is missing: {source}")
        with Image.open(source) as image:
            # Convert each generated image into its own full-frame landscape artwork.
            landscape = cover(image.convert("RGB"), 1280, 720)
            destination = final_dir / f"{scene['name']}.jpg"
            landscape.save(destination, "JPEG", quality=96, optimize=True)
        print(f"[visual-preview] saved standalone image: {destination.name}", flush=True)

    if len(list(final_dir.glob("*.jpg"))) != 3:
        raise RuntimeError("Visual preview did not produce exactly three standalone images.")
    print(f"[visual-preview] COMPLETE: 3 standalone 16:9 images -> {final_dir}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
