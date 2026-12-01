#!/usr/bin/env python3
"""Create a deterministic 75/25 compositor demo and contact sheet for CI evidence."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline.split75 import render_plates


SCENES = [
    {"text": "A research vessel cuts through the cold North Atlantic as the crew searches for a distant signal."},
    {"text": "Inside the navigation room, a radar sweep reveals a faint return beyond the edge of the storm."},
    {"text": "At dawn, the ship changes course toward a broken trail of ice drifting across the horizon."},
]


def gradient(size: tuple[int, int], top: tuple[int, int, int], bottom: tuple[int, int, int]) -> Image.Image:
    width, height = size
    image = Image.new("RGB", size)
    draw = ImageDraw.Draw(image)
    for y in range(height):
        t = y / max(1, height - 1)
        color = tuple(round(a * (1 - t) + b * t) for a, b in zip(top, bottom))
        draw.line((0, y, width, y), fill=color)
    return image


def make_demo_art(path: Path, index: int) -> None:
    width, height = 960, 720
    if index == 1:
        image = gradient((width, height), (47, 75, 98), (195, 157, 119))
        draw = ImageDraw.Draw(image)
        draw.ellipse((690, 95, 805, 210), fill=(237, 205, 151))
        draw.polygon([(0, 425), (180, 380), (360, 430), (520, 390), (720, 425), (960, 370),
                      (960, 720), (0, 720)], fill=(40, 91, 111))
        draw.polygon([(140, 490), (760, 490), (680, 585), (250, 585)], fill=(32, 42, 49))
        draw.polygon([(395, 350), (540, 350), (585, 485), (355, 485)], fill=(209, 204, 185))
        draw.rectangle((445, 300, 480, 385), fill=(67, 75, 77))
        for x in range(180, 900, 105):
            draw.arc((x, 530, x + 100, 570), 180, 350, fill=(213, 222, 219), width=4)
    elif index == 2:
        image = gradient((width, height), (57, 71, 77), (168, 130, 91))
        draw = ImageDraw.Draw(image)
        draw.rectangle((70, 70, 890, 650), fill=(111, 77, 53), outline=(36, 43, 42), width=16)
        draw.rectangle((135, 125, 825, 590), fill=(31, 52, 60), outline=(211, 190, 151), width=8)
        draw.ellipse((330, 205, 735, 610), outline=(88, 177, 163), width=12)
        draw.ellipse((410, 285, 655, 530), outline=(88, 177, 163), width=7)
        draw.line((532, 405, 715, 265), fill=(218, 83, 55), width=8)
        draw.ellipse((690, 240, 725, 275), fill=(245, 203, 105))
        draw.rectangle((175, 155, 350, 215), fill=(199, 186, 151))
        draw.polygon([(0, 650), (960, 630), (960, 720), (0, 720)], fill=(54, 42, 35))
    else:
        image = gradient((width, height), (214, 145, 105), (69, 116, 135))
        draw = ImageDraw.Draw(image)
        draw.ellipse((715, 105, 855, 245), fill=(255, 218, 151))
        draw.polygon([(0, 415), (160, 320), (300, 430), (445, 335), (610, 420), (760, 300),
                      (960, 410), (960, 720), (0, 720)], fill=(202, 220, 216))
        draw.polygon([(0, 535), (960, 470), (960, 720), (0, 720)], fill=(38, 94, 119))
        draw.polygon([(330, 490), (740, 490), (660, 555), (390, 555)], fill=(39, 51, 58))
        draw.polygon([(485, 345), (610, 345), (650, 480), (450, 480)], fill=(217, 212, 189))
    image.save(path, quality=94)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="split75-evidence", help="Evidence output directory.")
    args = parser.parse_args()
    output = Path(args.out).resolve()
    art = output / "source-art"
    plates = output / "plates"
    art.mkdir(parents=True, exist_ok=True)
    for index in range(1, len(SCENES) + 1):
        make_demo_art(art / f"scene_{index:03d}.jpg", index)

    rendered = render_plates(SCENES, art, plates, width=1280, height=720)
    thumbs = []
    for path in rendered:
        with Image.open(path) as image:
            thumbs.append(image.convert("RGB").resize((640, 360), Image.Resampling.LANCZOS))
    contact = Image.new("RGB", (640, 360 * len(thumbs)), (239, 235, 222))
    for index, image in enumerate(thumbs):
        contact.paste(image, (0, index * 360))
    contact.save(output / "contact-sheet.jpg", quality=92, optimize=True)
    print(f"[split75-demo] {len(rendered)} plates and contact sheet -> {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
