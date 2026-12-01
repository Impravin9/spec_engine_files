"""Orchestrator: story -> segment -> variety/theme -> narration+word sync -> render -> audio -> final MP4."""
from __future__ import annotations

import hashlib
import json
import random
import shutil
from pathlib import Path

from . import audio, audio_sync, compliance, director, prompts, story, variety
from .docu import DocuRenderer

RES = {"preview": (640, 360, 15), "540p": (960, 540, 30), "720p": (1280, 720, 30), "1080p": (1920, 1080, 30)}


def _load(script, plan_path):
    if plan_path:
        from core.contracts import load_json
        plan = load_json(plan_path)
        roles = {c.get("name"): c.get("role", "") for c in plan.get("characters", []) if isinstance(c, dict)}
        return plan["scenes"], plan.get("characters"), plan.get("title") or Path(script).stem, roles
    from animation_renderer import split_script
    from .script_parser import clean
    raw = Path(script).read_text(encoding="utf-8")
    return split_script(raw), None, clean(raw)[0] or Path(script).stem.replace("_", " ").title(), {}


def run(script, out, *, plan_path=None, resolution="720p", max_scenes=None, silent=False, tts=True,
        voice="en-US-AndrewMultilingualNeural", rate="+0%", workdir=None, nomusic=False, musicvol=.35,
        media="media", seed=None, whisper_model="base", history=None, look="archive", log=print,
        neural_images=False, neural_cache_dir=None, neural_model="echarlaix/stable-diffusion-v1-5-openvino",
        neural_device="CPU", neural_steps=16, model_cache_dir="models/huggingface", renderer="pillow", spec=False, spec_registry=None, captions=False, watermark=None, split75=False, split75_art=None, split75_steps=12):
    if renderer not in ("browser", "pillow"):
        raise ValueError("Renderer must be browser or pillow.")
    if renderer == "browser" and look not in ("cinematic", "archive"):
        raise ValueError("The browser renderer supports --look archive or cinematic. Use --renderer pillow for canva/classic looks.")
    if look not in ("canva", "classic", "cinematic", "archive"):
        raise ValueError("Unsupported visual look. Choose archive, cinematic, canva, or classic.")
    if neural_images and look == "canva":
        raise ValueError("--neural-images requires --look cinematic or --look classic; Canva rendering is unchanged.")
    if neural_images and renderer == "browser":
        raise ValueError("--neural-images currently uses the legacy Pillow renderer. Add --renderer pillow to keep local Stable Diffusion keyframes enabled.")
    if neural_images and split75:
        raise ValueError("--split75 composes local art plates; do not combine it with --neural-images in the same run.")
    if watermark and not Path(watermark).is_file():
        raise ValueError(f"Watermark image not found: {watermark}")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg is required (https://ffmpeg.org). Install it and retry.")
    W, H, fps = RES[resolution]
    output_size = (W, H)
    # Compose 1080p deliverables at 720p on constrained laptops, then upscale
    # once in FFmpeg. Final dimensions, fps, CRF, audio and visual treatment stay.
    if resolution == "1080p":
        W, H = 1280, 720
    scenes, pchars, title, roles = _load(script, plan_path)
    scenes = scenes[:max_scenes] if max_scenes else scenes
    if not scenes:
        raise ValueError("No scenes found in the input script/plan.")
    # A content-addressed production workspace prevents stale characters, narration,
    # shot plans, and generated assets from a previous script being reused.
    script_bytes = Path(script).read_bytes()
    identity_bytes = script_bytes
    if plan_path:
        identity_bytes += Path(plan_path).read_bytes()
    production_id = hashlib.sha256(identity_bytes).hexdigest()[:16]
    workspace_root = Path(workdir) if workdir else Path("cinema_work")
    wd = workspace_root / f"{Path(script).stem}_{production_id}"
    wd.mkdir(parents=True, exist_ok=True)
    hist_path = Path(history or wd.parent / "history.json")
    hist = variety.load_history(hist_path)

    log("[cinematic] 1/7 story intelligence + segmentation")
    scenes, bible = story.analyze(scenes, pchars)
    segs = director.segment(scenes)
    (wd / "story_bible.json").write_text(json.dumps(bible, indent=2), encoding="utf-8")

    log("[cinematic] 2/7 anti-repetition theme + archetypes")
    theme = variety.new_theme(hist_path, seed)
    arch = variety.assign_archetypes([s["text"] for s in segs], random.Random(theme["seed"]), hist[-1]["archetypes"] if hist else None)
    log(f"[cinematic] theme_seed={theme['seed']} {theme['palette']}/{theme['fonts']}/{theme['texture']}/{theme['transition']}")
    # Resolve plate paths before serializing the shot plan: the browser workers run
    # with web_renderer/ as their working directory, not the repository root.
    media_dir = Path(media).expanduser() if media else None
    if split75:
        from .split75 import render_plates

        split_dir = (wd / "split75_plates").resolve()
        source_art_dir = (
            Path(split75_art).expanduser().resolve()
            if split75_art else (wd / "split75_source_art").resolve()
        )
        render_plates(
            scenes, source_art_dir, split_dir, W, H, log=log,
            model=neural_model, device=neural_device, steps=split75_steps,
            model_cache_dir=model_cache_dir,
        )
        media_dir = split_dir
    elif media_dir and media_dir.is_dir():
        media_dir = media_dir.resolve()
    else:
        media_dir = None
    shots = director.build_shots(segs, bible, title, roles, media_dir, arch, theme["seed"])

    log("[cinematic] 3/7 narration + word-level sync")
    narr = {} if (silent or not tts) else audio.narrate(scenes, wd, voice, rate, log)
    durs: dict[int, float] = {}
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max(1, min(2, len(narr)))) as ex:
        pre = dict(zip(narr, ex.map(lambda c: (audio.probe_duration(c), None), narr.values())))
        todo = [p for p in narr if pre[p][0]]
        for p, w in zip(todo, ex.map(lambda p: audio_sync.transcribe(narr[p], wd, whisper_model), todo)):
            pre[p] = (pre[p][0], w)
    narr = {p: c for p, c in narr.items() if pre[p][0]}  # unreadable clips must not reach the mixer
    _warned = []
    for p, clip in narr.items():
        d = pre[p][0]
        if not d:
            continue
        idx = [i for i, s in enumerate(segs) if s["parent"] == p]
        words = pre[p][1]
        if words is None and not _warned:
            _warned.append(1)
            log("[cinematic] word-level sync unavailable, using proportional timing. Reason: "
                + (audio_sync.LAST_ERROR or "faster-whisper not installed (pip install faster-whisper)"))
        for i, dd in zip(idx, audio_sync.align([segs[i]["text"] for i in idx], words, d + .6)):
            durs[i] = dd
    shots = director.retime(shots, durs, fps)
    if look in ("cinematic", "archive"):
        from .visual_profiles import apply_cinematic_story_visuals
        shots = apply_cinematic_story_visuals(shots)
        log(f"[cinematic] visual profile: {look} documentary scenes")
    if spec:  # opt-in: per-script master spec -> per-character look drawn by the browser renderer
        from . import spec_engine
        spec_doc = spec_engine.build_spec(title, scenes, bible, production_id, spec_registry or wd.parent / "spec_registry.json")
        shots = spec_engine.attach(shots, spec_doc)
        (wd / "spec.json").write_text(json.dumps(spec_doc, indent=2, ensure_ascii=False), encoding="utf-8")
        (wd / "master_spec.md").write_text(spec_engine.render_markdown(spec_doc), encoding="utf-8")
        pr = prompts.build(spec_doc, shots)
        (wd / "shot_prompts.json").write_text(json.dumps(pr, indent=2, ensure_ascii=False), encoding="utf-8")
        (wd / "shot_prompts.md").write_text(prompts.render_markdown(pr), encoding="utf-8")
        log(f"[cinematic] spec: {spec_doc['era']}/{spec_doc['region']}/{spec_doc['mood']}, {len(spec_doc['cast'])} cast styles -> {wd / 'spec.json'}")
        if renderer != "browser":
            log("[cinematic] note: cast styles are drawn by the browser renderer only")
    shots = [{**s, "captions": bool(captions), "visual_style": look} for s in shots]
    total = (shots[-1]["frame_start"] + shots[-1]["frames"]) / fps
    (wd / "shotplan.json").write_text(json.dumps({"title": title, "production_id": production_id,
        "fps": fps, "resolution": [W, H], "theme": theme, "shots": shots}, indent=2, default=str), encoding="utf-8")

    rep = compliance.audit(shots, theme, hist[-1] if hist else None)
    (wd / "compliance.json").write_text(json.dumps(rep, indent=2), encoding="utf-8")
    log(f"[cinematic] variety audit: pass={rep['pass']} distinct_archetypes={rep['distinct_archetypes']} max_segment={rep['max_segment_seconds']}s")

    music, sfx, mixed = wd / "music.wav", wd / "sfx.wav", wd / "mix.wav"

    def _synth():
        if nomusic:
            audio._wav(music, __import__("numpy").zeros(int(total * audio.SR), "float32"))
        else:
            audio.make_music(music, total, shots)
        audio.make_sfx(sfx, total, shots)
    synth_ex = ThreadPoolExecutor(1)
    synth = synth_ex.submit(_synth)

    log(f"[cinematic] 4/7 rendering {len(shots)} shots, {total:.1f}s at {W}x{H}")
    video = wd / "video_silent.mp4"
    rplan, Rcls = {"shots": shots, "theme": theme}, DocuRenderer
    if look == "canva":
        from .canva import CanvaRenderer as Rcls
        rplan["look"] = "canva"
    if renderer == "browser":
        from .browser_renderer import render_video
        render_video(wd / "shotplan.json", video, ffmpeg=ffmpeg, width=W, height=H,
                     output_width=output_size[0], output_height=output_size[1], fps=fps, log=log, watermark=watermark)
    elif Rcls is DocuRenderer:
        Rcls(
            rplan, W, H, fps, output_size=output_size,
            neural_images=neural_images,
            neural_cache_dir=neural_cache_dir or (wd / "neural_assets"),
            neural_model=neural_model,
            neural_device=neural_device,
            neural_steps=neural_steps,
            model_cache_dir=model_cache_dir,
            watermark=watermark,
            log=log,
        ).render(str(video), ffmpeg, log)
    else:
        Rcls(rplan, W, H, fps, output_size=output_size, watermark=watermark).render(str(video), ffmpeg, log)

    log("[cinematic] 5/7 audio")
    synth.result()  # music/sfx were generated during the render
    synth_ex.shutdown()
    starts: dict[int, float] = {}
    for s in shots:
        starts.setdefault(s["parent"], s["start"])
    audio.mix(mixed, total, music, sfx, [(p, starts[i] + .15) for i, p in sorted(narr.items())], musicvol, ffmpeg)

    log("[cinematic] 6/7 final assembly")
    srt = wd / "captions.srt"
    if captions:
        audio.write_srt(srt, shots)
    audio.assemble(video, mixed, srt if captions else None, out, ffmpeg)

    log("[cinematic] 7/7 history log")
    variety.record_run(hist_path, theme, shots)
    log(f"[cinematic] done -> {out}")
    return Path(out)
