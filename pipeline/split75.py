"""Build 16:9 storyboard plates: 75% story artwork + 25% concept-card sidebar.

The plates are numbered scene_001.jpg, scene_002.jpg, ... so the cinematic
pipeline can use them directly as local scene plates.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

from PIL import Image, ImageDraw, ImageFont

STOP = set("""
a about above after again against all also am an and any are as at be because been
before being below between both but by can could did do does doing down during each
few for from further had has have having he her here hers herself him himself his
how i if in into is it its itself just me more most my myself no nor not of off on
once only or other our ours ourselves out over own same she should so some such than
that the their theirs them themselves then there these they this those through to
too under until up very was we were what when where which while who whom why will
with would you your yours yourself yourselves
""".split())

PALETTE = [
    (190, 63, 48),
    (46, 105, 139),
    (50, 126, 91),
    (190, 127, 43),
    (112, 79, 139),
]
INK = (39, 43, 42)
PAPER = (250, 247, 237)


def _font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    names = (
        ("arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf")
        if bold else
        ("arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf")
    )
    for name in names:
        try:
            return ImageFont.truetype(name, max(8, int(size)))
        except OSError:
            continue
    return ImageFont.load_default()


def _scene_text(scene: Any) -> str:
    if isinstance(scene, dict):
        value = scene.get("text") or scene.get("narration") or scene.get("script") or ""
    else:
        value = scene
    return re.sub(r"\s+", " ", str(value or "")).strip()


def load_scenes(script: str | Path, plan: str | Path | None = None) -> list[dict[str, str]]:
    """Load the same paragraph/three-sentence scene grouping used by animation_renderer."""
    if plan:
        plan_path = Path(plan).expanduser()
        data = json.loads(plan_path.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict) or not isinstance(data.get("scenes"), list):
            raise ValueError(f"Plan must contain a scenes array: {plan_path}")
        scenes = [{"text": _scene_text(item)} for item in data["scenes"]]
    else:
        from .script_parser import clean

        raw = Path(script).expanduser().read_text(encoding="utf-8-sig")
        _, body = clean(raw)
        paragraphs = [
            re.sub(r"\s+", " ", part).strip()
            for part in re.split(r"\n\s*\n", body)
            if part.strip()
        ]
        if len(paragraphs) <= 1:
            sentences = [
                part.strip()
                for part in re.split(r"(?<=[.!?])\s+", " ".join(paragraphs))
                if part.strip()
            ]
            paragraphs = [
                " ".join(sentences[i:i + 3])
                for i in range(0, len(sentences), 3)
            ]
        scenes = [{"text": text} for text in paragraphs]

    scenes = [scene for scene in scenes if scene["text"]]
    if not scenes:
        raise ValueError("No non-empty scenes found in the script or plan.")
    return scenes


def keywords(text: str, count: int = 4) -> list[str]:
    """Pick stable, readable concept labels using repetition, specificity and name cues."""
    words = re.findall(r"[A-Za-z][A-Za-z'-]{2,}", text)
    scores: Counter[str] = Counter()
    display: dict[str, str] = {}
    for word in words:
        key = word.lower()
        if key in STOP:
            continue
        scores[key] += 1.0 + min(len(key), 14) / 30
        if word[0].isupper():
            scores[key] += 0.65
        display.setdefault(key, word.strip("'-").title())
    ranked = sorted(scores, key=lambda key: (-scores[key], -len(key), key))
    return [display[key] for key in ranked[:count]] or ["Scene"]


def _wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont,
          max_width: int, max_lines: int | None = None) -> list[str]:
    words = str(text).split()
    if not words:
        return [""]
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if current and draw.textlength(candidate, font=font) > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    if max_lines is not None and len(lines) > max_lines:
        lines = lines[:max_lines]
        last = lines[-1]
        while last and draw.textlength(last + "…", font=font) > max_width:
            last = last[:-1].rstrip()
        lines[-1] = (last + "…") if last else "…"
    return lines


def _draw_lines(draw: ImageDraw.ImageDraw, lines: Iterable[str], xy: tuple[int, int],
                font: ImageFont.ImageFont, fill: tuple[int, int, int], spacing: int) -> int:
    x, y = xy
    for line in lines:
        draw.text((x, y), line, font=font, fill=fill)
        y += spacing
    return y


def concept_card(width: int, height: int, text: str, scene_index: int) -> Image.Image:
    """Create a readable, print-like concept map sized for a narrow 25% sidebar."""
    im = Image.new("RGB", (width, height), PAPER)
    draw = ImageDraw.Draw(im)
    margin = max(8, round(width * 0.065))
    accent = PALETTE[(scene_index - 1) % len(PALETTE)]
    draw.rounded_rectangle(
        (4, 4, width - 5, height - 5),
        radius=max(5, round(width * 0.035)),
        outline=(80, 75, 63),
        width=max(1, width // 150),
    )

    dot_step = max(8, width // 20)
    dot_r = max(1, width // 110)
    for x in range(margin, width - margin, dot_step):
        draw.ellipse((x, 9, x + dot_r, 9 + dot_r), fill=(135, 126, 106))
        draw.ellipse((x, height - 10 - dot_r, x + dot_r, height - 10), fill=(135, 126, 106))

    label_font = _font(max(9, int(width * 0.047)), bold=True)
    draw.text((margin, margin + 2), f"SCENE {scene_index:03d}", font=label_font, fill=INK)
    draw.text((width - margin, margin + 2), "FIELD NOTES", font=label_font, fill=accent, anchor="ra")
    top_rule = margin + max(24, int(width * 0.12))
    draw.line((margin, top_rule, width - margin, top_rule), fill=(172, 161, 139), width=2)

    terms = keywords(text, 4)
    inner_width = max(12, width - 2 * margin)
    title_font_size = max(12, int(width * 0.105))
    title_font = _font(title_font_size, bold=True)
    title_lines = _wrap(draw, terms[0].upper(), title_font, inner_width, max_lines=3)
    title_line_height = int(title_font_size * 1.18)
    title_y = top_rule + max(12, int(height * 0.035))
    title_y = _draw_lines(draw, title_lines, (margin, title_y), title_font, accent, title_line_height)
    section_y = min(height - margin - 100, title_y + max(14, int(height * 0.045)))
    section_font = _font(max(9, int(width * 0.043)), bold=True)
    draw.text((margin, section_y), "KEY IDEAS", font=section_font, fill=(103, 96, 81))
    draw.line((margin, section_y + max(16, int(width * 0.08)), width - margin, section_y + max(16, int(width * 0.08))),
              fill=(196, 185, 163), width=1)

    ideas = terms[1:4] or ["Story beat"]
    list_top = section_y + max(30, int(width * 0.15))
    list_bottom = height - margin - max(22, int(width * 0.12))
    slot = max(36, (list_bottom - list_top) // max(1, len(ideas)))
    body_size = max(9, min(25, int(width * 0.075)))
    body_font = _font(body_size, bold=True)
    circle_r = max(7, int(width * 0.043))
    for number, idea in enumerate(ideas, start=1):
        y = list_top + (number - 1) * slot
        cy = y + max(circle_r, body_size // 2)
        draw.ellipse((margin, cy - circle_r, margin + 2 * circle_r, cy + circle_r), fill=PALETTE[(scene_index + number - 1) % len(PALETTE)])
        draw.text((margin + circle_r, cy), str(number), font=_font(max(8, circle_r), bold=True),
                  fill=(255, 255, 255), anchor="mm")
        text_x = margin + 2 * circle_r + max(6, int(width * 0.035))
        available = max(8, width - margin - text_x)
        lines = _wrap(draw, idea, body_font, available, max_lines=2)
        _draw_lines(draw, lines, (text_x, y), body_font, INK, int(body_size * 1.28))

    footer_font = _font(max(8, int(width * 0.035)), bold=True)
    draw.text((width // 2, height - margin - 2), "STORY  •  CONTEXT  •  DETAIL",
              font=footer_font, fill=(123, 114, 96), anchor="ms")
    return im


def cover(image: Image.Image, width: int, height: int) -> Image.Image:
    if width < 1 or height < 1:
        raise ValueError("Cover dimensions must be positive.")
    scale = max(width / image.width, height / image.height)
    resized = image.resize(
        (max(width, round(image.width * scale)), max(height, round(image.height * scale))),
        Image.Resampling.LANCZOS,
    )
    left = (resized.width - width) // 2
    top = (resized.height - height) // 2
    return resized.crop((left, top, left + width, top + height))


def find_art(art_dir: Path, scene_index: int) -> Path | None:
    stem = f"scene_{scene_index:03d}"
    for extension in ("jpg", "jpeg", "png", "webp"):
        candidate = art_dir / f"{stem}.{extension}"
        if candidate.is_file():
            return candidate
    # Accept non-zero-padded names from older hand-made art folders too.
    for extension in ("jpg", "jpeg", "png", "webp"):
        candidate = art_dir / f"scene_{scene_index}.{extension}"
        if candidate.is_file():
            return candidate
    return None


def _missing_art(width: int, height: int, scene_index: int) -> Image.Image:
    im = Image.new("RGB", (width, height), (56, 61, 58))
    draw = ImageDraw.Draw(im)
    for y in range(0, height, max(12, height // 30)):
        shade = 56 + int(24 * y / max(1, height))
        draw.line((0, y, width, y), fill=(shade, shade + 3, shade), width=2)
    draw.rounded_rectangle((width * .08, height * .34, width * .92, height * .66),
                           radius=max(4, width // 50), fill=(32, 38, 36), outline=(215, 202, 169), width=2)
    draw.text((width // 2, height * .45), f"MISSING ART  /  SCENE {scene_index:03d}",
              font=_font(max(12, min(32, width // 24)), bold=True), fill=(255, 245, 220), anchor="mm")
    draw.text((width // 2, height * .55), "Add art/scene_NNN.jpg",
              font=_font(max(10, min(22, width // 35))), fill=(210, 207, 194), anchor="mm")
    return im


def render_plates(scenes: Iterable[Any], art_dir: str | Path = "art",
                  out_dir: str | Path = "media", width: int = 1280, height: int = 720,
                  log=print) -> list[Path]:
    """Render one composite plate per source scene and write matching AI art prompts."""
    if width < 128 or height < 96:
        raise ValueError("Plate size must be at least 128x96 pixels.")
    scene_list = [_scene_text(scene) for scene in scenes]
    scene_list = [text for text in scene_list if text]
    if not scene_list:
        raise ValueError("No scenes to compose.")

    art_path, output_path = Path(art_dir).expanduser(), Path(out_dir).expanduser()
    art_path.mkdir(parents=True, exist_ok=True)
    output_path.mkdir(parents=True, exist_ok=True)
    left_width = round(width * 0.75)
    right_width = width - left_width
    prompt_lines: list[str] = []
    rendered: list[Path] = []

    for index, text in enumerate(scene_list, start=1):
        art_file = find_art(art_path, index)
        if art_file:
            with Image.open(art_file) as source:
                left = cover(source.convert("RGB"), left_width, height)
        else:
            left = _missing_art(left_width, height, index)
            log(f"[split75] no art for scene {index}: expected {art_path / f'scene_{index:03d}.jpg'}")

        frame = Image.new("RGB", (width, height), PAPER)
        frame.paste(left, (0, 0))
        frame.paste(concept_card(right_width, height, text, index), (left_width, 0))
        draw = ImageDraw.Draw(frame)
        divider_x = left_width
        for y in range(0, height, max(12, height // 30)):
            draw.line((divider_x, y, divider_x, min(height, y + max(5, height // 60))),
                      fill=INK, width=max(2, width // 320))
        destination = output_path / f"scene_{index:03d}.jpg"
        frame.save(destination, format="JPEG", quality=95, optimize=True, progressive=True)
        rendered.append(destination)
        prompt_lines.append(
            f"scene_{index:03d}: hand-painted illustrated storybook scene, warm earthy palette, "
            f"rich environmental detail, cinematic lighting, period-accurate where relevant, "
            f"4:3 composition, no text, no watermark. Scene: {text[:260]}"
        )

    prompts_path = art_path / "prompts.txt"
    prompts_path.write_text("\n\n".join(prompt_lines), encoding="utf-8")
    log(f"[split75] rendered {len(rendered)} plates -> {output_path.resolve()}")
    log(f"[split75] art prompts -> {prompts_path.resolve()}")
    return rendered


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compose numbered 16:9 scene plates with 75% story art and a 25% concept-card sidebar."
    )
    parser.add_argument("script", help="Input story/script text file.")
    parser.add_argument("--plan", help="Optional JSON storyboard plan.")
    parser.add_argument("--art", default="art", help="Folder with art/scene_NNN.jpg|png|webp.")
    parser.add_argument("--out", default="media", help="Folder for composite media/scene_NNN.jpg plates.")
    parser.add_argument("--w", type=int, default=1280, help="Output width.")
    parser.add_argument("--h", type=int, default=720, help="Output height.")
    args = parser.parse_args(argv)
    try:
        scenes = load_scenes(args.script, args.plan)
        render_plates(scenes, args.art, args.out, args.w, args.h)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    return 0


__all__ = ["concept_card", "cover", "find_art", "keywords", "load_scenes", "main", "render_plates"]
