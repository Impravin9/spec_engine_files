"""Build full-frame scene plates with a video-wide 75% AI-art / 25% explainer mix.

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
        from .script_parser import clean, merge_date_context

        raw = Path(script).expanduser().read_text(encoding="utf-8-sig")
        _, body = clean(raw)
        paragraphs = [
            re.sub(r"\s+", " ", part).strip()
            for part in re.split(r"\n\s*\n", body)
            if part.strip()
        ]
        paragraphs = merge_date_context(paragraphs)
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


def _model_snapshot(model: str, model_cache_dir: str | Path) -> tuple[str, Path]:
    """Resolve a cached Hugging Face OpenVINO snapshot without network access."""
    model_key = "models--" + model.replace("/", "--")
    direct = Path(model).expanduser()
    if direct.is_dir() and (direct / "model_index.json").is_file():
        # If the user supplied a snapshot path, pass its actual HF cache root too.
        if direct.parent.name == "snapshots" and direct.parent.parent.name.startswith("models--"):
            cache_root = direct.parent.parent.parent
        else:
            cache_root = Path(model_cache_dir).expanduser()
        return str(direct.resolve()), cache_root.resolve()

    roots: list[Path] = [Path(model_cache_dir).expanduser()]
    import os

    for env_name in ("HF_HUB_CACHE", "HUGGINGFACE_HUB_CACHE"):
        value = os.environ.get(env_name)
        if value:
            roots.append(Path(value).expanduser())
    hf_home = os.environ.get("HF_HOME")
    if hf_home:
        roots.extend((Path(hf_home).expanduser() / "hub", Path(hf_home).expanduser()))
    roots.extend((
        Path.home() / ".cache" / "huggingface" / "hub",
        Path.home() / "Documents" / "spec_engine_files_publish" / "models" / "huggingface",
    ))

    seen: set[str] = set()
    for root in roots:
        key = str(root.resolve()).casefold()
        if key in seen:
            continue
        seen.add(key)
        snapshots = root / model_key / "snapshots"
        candidates = [
            folder for folder in snapshots.iterdir()
            if folder.is_dir() and (folder / "model_index.json").is_file()
        ] if snapshots.is_dir() else []
        if candidates:
            chosen = max(candidates, key=lambda folder: folder.stat().st_mtime)
            return str(chosen.resolve()), root.resolve()

    # A model ID can still be resolved from the specified cache by Optimum,
    # but local_files_only below prevents an accidental network download.
    return model, Path(model_cache_dir).expanduser()


def _scene_prompt(text: str, tokenizer: Any | None = None) -> str:
    """Build a concise image-first prompt within Stable Diffusion 1.5's 77-token limit."""
    clean = re.sub(r"\s+", " ", text).strip()
    prefix = (
        "Full-color cinematic 2.5D documentary illustration, clear main subject, "
        "detailed setting, rich texture, natural dramatic light. Scene: "
    )
    suffix = ". No text, labels, logos, or watermark."

    # CLIP in Stable Diffusion 1.5 accepts at most 77 tokens, including special
    # tokens. Trim the narration by token count instead of letting CLIP silently
    # discard the end of the scene description.
    if tokenizer is not None:
        try:
            max_tokens = min(77, int(getattr(tokenizer, "model_max_length", 77)))
            prefix_ids = tokenizer(prefix, add_special_tokens=False).input_ids
            suffix_ids = tokenizer(suffix, add_special_tokens=False).input_ids
            scene_ids = tokenizer(clean, add_special_tokens=False).input_ids
            budget = max(1, max_tokens - len(prefix_ids) - len(suffix_ids) - 2)
            clean = tokenizer.decode(scene_ids[:budget], skip_special_tokens=True).strip()
        except Exception:
            clean = " ".join(clean.split()[:28])
    else:
        # Keep compatibility with lightweight test doubles and non-CLIP wrappers.
        clean = " ".join(clean.split()[:28])

    return prefix + clean + suffix


def generate_missing_art(
    scenes: Iterable[Any],
    art_dir: str | Path,
    *,
    model: str = "echarlaix/stable-diffusion-v1-5-openvino",
    device: str = "CPU",
    steps: int = 12,
    model_cache_dir: str | Path = "models/huggingface",
    log=print,
) -> list[Path]:
    """Generate missing scene art locally through the cached OpenVINO SD 1.5 model.

    The OpenVINO pipeline is loaded and compiled once per run, then reused for all
    scenes. Generated source images are cached as art/scene_NNN.png.
    """
    if not 4 <= int(steps) <= 30:
        raise ValueError("Split75 inference steps must be between 4 and 30.")
    if device not in ("CPU", "GPU"):
        raise ValueError("OpenVINO device must be CPU or GPU.")

    art_path = Path(art_dir).expanduser()
    art_path.mkdir(parents=True, exist_ok=True)
    scene_list = [_scene_text(scene) for scene in scenes]
    missing = [
        (index, text) for index, text in enumerate(scene_list, start=1)
        if text and find_art(art_path, index) is None
    ]
    if not missing:
        return []

    try:
        from optimum.intel import OVStableDiffusionPipeline
    except ImportError as exc:
        raise RuntimeError(
            "Split75 needs the local OpenVINO generator. Install it with "
            "python -m pip install -r requirements-neural.txt."
        ) from exc

    model_source, cache_root = _model_snapshot(model, model_cache_dir)
    log(f"[split75] loading local OpenVINO model: {model_source}")
    try:
        load_options = {
            "export": False,
            "compile": False,
            "local_files_only": True,
        }
        # Passing cache_dir alongside an absolute snapshot path makes some
        # Optimum/Diffusers versions reinterpret that path as a Hub model ID.
        # A real local directory is already self-contained; only model IDs
        # need the explicit cache root.
        if not Path(model_source).expanduser().is_dir():
            load_options["cache_dir"] = str(cache_root)
        pipe = OVStableDiffusionPipeline.from_pretrained(model_source, **load_options)
        if device != "CPU":
            pipe.to(device)
        try:
            pipe.reshape(batch_size=1, height=512, width=512, num_images_per_prompt=1)
            pipe.compile()
            log("[split75] OpenVINO static 512x512 compilation ready")
        except Exception as exc:
            # The model has already been proven to run with dynamic shapes on
            # this machine. Keep that working path if static compilation fails.
            log(f"[split75] static compilation unavailable; using dynamic inference ({type(exc).__name__}: {exc})")
    except Exception as exc:
        raise RuntimeError(
            f"Could not prepare the local OpenVINO model ({type(exc).__name__}: {exc}). "
            "Verify the cached model snapshot and retry with the CPU device."
        ) from exc

    generated: list[Path] = []
    log(f"[split75] generating {len(missing)} original scene images at 512x512, {steps} steps, {device}")
    for index, text in missing:
        destination = art_path / f"scene_{index:03d}.png"
        log(f"[split75] scene {index}/{len(scene_list)}: {text[:105]}")
        try:
            result = pipe(
                prompt=_scene_prompt(text, getattr(pipe, "tokenizer", None)),
                negative_prompt=(
                    "monochrome, sepia-only, brown color wash, muddy colors, "
                    "plain single-color background, blank frame, blurry, low detail, "
                    "text, letters, logo, watermark"
                ),
                height=512,
                width=512,
                guidance_scale=7.5,
                num_inference_steps=int(steps),
            )
            image = result.images[0].convert("RGB")
            temporary = destination.with_name(destination.stem + ".tmp.png")
            image.save(temporary, format="PNG")
            temporary.replace(destination)
            generated.append(destination)
        except Exception as exc:
            raise RuntimeError(
                f"OpenVINO image generation failed for scene {index} "
                f"({type(exc).__name__}: {exc}). No placeholder was substituted."
            ) from exc
    log(f"[split75] generated {len(generated)} original images -> {art_path.resolve()}")
    return generated


def render_plates(scenes: Iterable[Any], art_dir: str | Path = "art",
                  out_dir: str | Path = "media", width: int = 1280, height: int = 720,
                  log=print, generate_missing: bool = True,
                  model: str = "echarlaix/stable-diffusion-v1-5-openvino",
                  device: str = "CPU", steps: int = 12,
                  model_cache_dir: str | Path = "models/huggingface") -> list[Path]:
    """Create a video-wide 75/25 mix: full-frame AI story art and full-frame explainers.

    The ratio is across the complete scene sequence, never a split inside an image.
    AI art is generated only for the 75% story scenes. The remaining scenes become
    full-frame concept cards, distributed through the sequence rather than grouped.
    """
    if width < 128 or height < 96:
        raise ValueError("Plate size must be at least 128x96 pixels.")
    scene_list = [_scene_text(scene) for scene in scenes]
    if not scene_list or not any(scene_list):
        raise ValueError("No scenes to compose.")

    art_path, output_path = Path(art_dir).expanduser(), Path(out_dir).expanduser()
    art_path.mkdir(parents=True, exist_ok=True)
    output_path.mkdir(parents=True, exist_ok=True)

    total = len(scene_list)
    explainer_count = total // 4
    explainer_indices = {
        min(total - 1, max(0, round((slot + 0.5) * total / explainer_count - 0.5)))
        for slot in range(explainer_count)
    } if explainer_count else set()
    # Blank entries preserve original scene numbering in scene_NNN.png cache files.
    art_scenes = ["" if (i - 1) in explainer_indices else text
                  for i, text in enumerate(scene_list, start=1)]
    if generate_missing:
        generate_missing_art(
            art_scenes, art_path, model=model, device=device, steps=steps,
            model_cache_dir=model_cache_dir, log=log,
        )

    prompt_lines: list[str] = []
    rendered: list[Path] = []
    for index, text in enumerate(scene_list, start=1):
        if (index - 1) in explainer_indices:
            frame = concept_card(width, height, text, index)
            prompt_lines.append(f"scene_{index:03d}: full-frame explanatory concept card; no AI image plate")
            log(f"[split75] scene {index}/{total}: full-frame explainer ({len(explainer_indices)}/{total})")
        else:
            art_file = find_art(art_path, index)
            if art_file:
                with Image.open(art_file) as source:
                    frame = cover(source.convert("RGB"), width, height)
            elif generate_missing:
                raise RuntimeError(
                    f"AI artwork missing for story scene {index}: expected {art_path / f'scene_{index:03d}.png'}"
                )
            else:
                frame = _missing_art(width, height, index)
                log(f"[split75] no art for scene {index}: expected {art_path / f'scene_{index:03d}.jpg'}")
            prompt_lines.append(
                f"scene_{index:03d}: original full-frame AI story illustration, wide cinematic composition, "
                f"rich specific setting and action, vivid natural color, detailed atmosphere, no text or watermark. "
                f"Source narration: {text[:500]}"
            )
            log(f"[split75] scene {index}/{total}: full-frame AI story image")
        destination = output_path / f"scene_{index:03d}.jpg"
        frame.save(destination, format="JPEG", quality=95, optimize=True, progressive=True)
        rendered.append(destination)

    prompts_path = art_path / "prompts.txt"
    prompts_path.write_text("\n\n".join(prompt_lines), encoding="utf-8")
    story_count = total - len(explainer_indices)
    log(f"[split75] complete video mix: {story_count}/{total} full-frame AI story images, "
        f"{len(explainer_indices)}/{total} full-frame explainers")
    log(f"[split75] rendered {len(rendered)} full-frame plates -> {output_path.resolve()}")
    log(f"[split75] scene prompts -> {prompts_path.resolve()}")
    return rendered

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate original scene art locally with OpenVINO, then compose 75/25 cinematic scene plates."
    )
    parser.add_argument("script", help="Input story/script text file.")
    parser.add_argument("--plan", help="Optional JSON storyboard plan.")
    parser.add_argument("--art", default="art", help="Folder for generated/reused scene art (no input images required).")
    parser.add_argument("--out", default="media", help="Folder for composite media/scene_NNN.jpg plates.")
    parser.add_argument("--w", type=int, default=1280, help="Output width.")
    parser.add_argument("--h", type=int, default=720, help="Output height.")
    parser.add_argument("--model", default="echarlaix/stable-diffusion-v1-5-openvino", help="Local OpenVINO Stable Diffusion model ID or snapshot folder.")
    parser.add_argument("--device", choices=("CPU", "GPU"), default="CPU", help="OpenVINO inference device.")
    parser.add_argument("--steps", type=int, default=12, help="Inference steps per generated scene image (4-30).")
    parser.add_argument("--model-cache", default="models/huggingface", help="Local Hugging Face model cache root.")
    args = parser.parse_args(argv)
    try:
        scenes = load_scenes(args.script, args.plan)
        render_plates(
            scenes, args.art, args.out, args.w, args.h,
            model=args.model, device=args.device, steps=args.steps,
            model_cache_dir=args.model_cache,
        )
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    return 0


__all__ = ["concept_card", "cover", "find_art", "generate_missing_art", "keywords", "load_scenes", "main", "render_plates"]
