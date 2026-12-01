# AI-Cinema-Engine

A Python-based hybrid cinema pipeline with an offline procedural animation backend by default, plus separate LEGO and legacy realistic documentary renderers.


## Setup (cinematic + spec, the default working path)

```
python -m pip install -r requirements-cinematic.txt
winget install Gyan.FFmpeg
# If Playwright is already installed in another project, it is reused automatically.
# Otherwise install it once:
npm install --prefix web_renderer
npx --prefix web_renderer playwright install chromium
# Optional: point to an existing install explicitly:
# $env:PLAYWRIGHT_MODULES="C:\Users\Pravin\Documents\spec_engine_files\spec_engine_files_fixed\web_renderer\node_modules\playwright"
python cinema.py myscript.txt out.mp4 --style cinematic --look archive --cinematic-res preview --max-scenes 3 --spec
```

The browser renderer searches the previous `spec_engine_files_fixed` project for an existing Playwright package and reuses the same user-level Chromium cache. You can also set `PLAYWRIGHT_MODULES` to the existing `node_modules\\playwright` folder; no duplicate install is needed. If no Playwright install exists, install it once as shown above. Without Node/Chromium, use `--renderer pillow`. Without `edge-tts` or internet, narration falls back to Windows System.Speech when available.
`--style animation|lego|realistic` are compatibility shims that render through the cinematic engine.


## Editor-Hub style (default cinematic look)

- 30 fps, H.264 + AAC stereo 44.1 kHz, `--cinematic-res 1080p` = 1920x1080; voice-forward mix levelled to about -23 LUFS, quiet music bed, light whoosh SFX.
- One short idea per shot (1.5-2.8 s): wide, medium acting, object close-up, concept slide (cream whiteboard), occasional face close-up.
- Archival-documentary collage: aged cartographic paper, layered evidence panels, pinned labels, red route markings, radar/satellite/aircraft/ship diagrams, stamped identifiers and slow camera drift. The original doodle look remains available with `--look cinematic`.
- Keyword label (serif, top-left) when a new name/place/year is spoken; "?" hook slide; era timeline; subscribe/bell outro.
- `--watermark logo.png` draws your logo bottom-right on every frame (nothing is drawn without it). `--captions` adds subtitles (off by default).
- With `--spec`, `cinema_work/<script>_<id>/shot_prompts.md` holds one AI image prompt per shot + character reference prompts + the negative prompt.

## Current architecture

- `cinema.py`: unified command-line entry point and renderer selection.
- `core/contracts.py`: shared validation/inspection for the existing LEGO and modern storyboard JSON formats.
- `core/runner.py`: launches the preserved renderer as a subprocess, isolates its working directory and reports failures.
- `lego_boost.py` / `lego_ai.py` / `lego_director.py` / `lego_engine_v2.py`: existing LEGO pipeline (preserved).
- `lego_modern.py`: realistic archive-photo documentary renderer with local cinematic editing and licence provenance.

The orchestration layer deliberately delegates to the existing renderers instead of importing and patching their internal modules. This avoids the current legacy import chain leaking into the new entry point.

## Quick start (Windows PowerShell)

Install Python dependencies:

```powershell
python -m pip install -r requirements-cinema.txt
winget install Gyan.FFmpeg
```

For a zero-paid-service workflow, reuse a storyboard with --plan plan.json, or run a local Ollama model for planning with --provider ollama. The renderer's image downloader does not use Gemini, Pexels, Pollinations or paid video-generation APIs.

### Local neural cinematic visuals (Stable Diffusion + Intel OpenVINO)

The archive look is composed locally from original Canvas illustrations and layered graphic elements; it does not download third-party photographs. Add original or licensed local assets under `media/` when photographic plates are required.\n\nThe cinematic renderer has an **opt-in local neural image-generation backend**. It uses Stable Diffusion 1.5 exported for Intel OpenVINO, generates one original 512x512 keyframe per eligible hero scene, caches the images, and composites them through the existing camera, grading, overlays, audio and FFmpeg pipeline. The normal renderer remains unchanged unless `--neural-images` is supplied.

The default model is `echarlaix/stable-diffusion-v1-5-openvino` (CreativeML Open RAIL-M). Its published OpenVINO model files are approximately 4.3 GB. First use requires an internet connection to download the model; subsequent generation runs use the local model cache. See the [model card](https://huggingface.co/echarlaix/stable-diffusion-v1-5-openvino) and [Optimum Intel inference guide](https://huggingface.co/docs/optimum-intel/en/openvino/tutorials/diffusers).

Install the optional dependencies separately:

```powershell
python -m pip install -r requirements-neural.txt
```

Start with a short CPU test:

```powershell
python cinema.py myscript.txt neural_preview.mp4 --style cinematic --look cinematic --renderer pillow --cinematic-res preview --max-scenes 2 --neural-images --neural-device CPU --neural-steps 12
```

- Use `--neural-device GPU` only if the Intel graphics driver and OpenVINO GPU plugin work on your machine. CPU is the safe default.
- `--neural-steps` accepts 4-30. More steps can improve image quality but increase generation time.
- Generated images are stored under `cinema_work/neural_assets`; model weights are stored under `models/huggingface`. Neither folder belongs in Git.
- Existing user-provided scene plates take precedence. Only eligible hero scenes are generated; title cards and remaining graphic layouts keep their existing rendering.
- Prompts use only the current scene narration and its grounded cast/location metadata. Unmentioned military subjects are explicitly discouraged.
- Stable Diffusion 1.5 is a text-to-image model, not a trained character-identity system. Named characters are included in prompts, but exact face/clothing continuity across different scenes is not guaranteed yet. A later reference-image/img2img stage is needed for stronger character identity persistence.
- CPU generation on an i5 laptop is slow. Generate a short preview first; the keyframe cache prevents repeat generation when you rerender the same scenes.

### Realistic film mode (free-asset workflow)

The realistic renderer uses **free, licence-filtered still images by default**. It does not call paid image or video-generation APIs.

- realistic_director.py derives scene-specific archive queries from the narration, selects shot sizes/camera direction, rejects unsupported named cast and writes period-aware prompts.
- The visual search order is: your own numbered files in media/ → Wikimedia Commons → Openverse.
- The automatic downloader accepts only Public Domain/PDM, CC0 and CC BY images. It deliberately rejects non-commercial, no-derivatives and share-alike licences in the default workflow.
- Every downloaded image records its title, creator, licence, licence URL and original source URL. The renderer writes both output_credits.txt (for your YouTube description) and output_assets.json (a machine-readable provenance record).
- Your own images and videos are not automatically assumed to be copyright-safe: only add assets you created or have permission/licence to use.
- If no acceptable image is found, rendering stops rather than silently downloading a random copyrighted image. Use --allow-cards only if you want a locally designed original graphic as fallback.
- The renderer applies local crop/resize, colour grading, cinematic movement, captions, transitions, sound effects, music and voiceover with Python/Pillow/FFmpeg.

#### Offline-first asset preparation (recommended)

The engine does **not** search image websites while encoding the final film. It prepares the full image set first and stores it in a persistent folder named after the script and its content hash. If a source website rate-limits or the internet disconnects halfway through, completed scene images and their licence records remain saved. Rerunning the same command resumes the missing scenes; the final render does not begin until every required scene has an image.

1. Prepare the entire image set and stop before video rendering:

```powershell
python cinema.py myscript.txt output.mp4 --style realistic --plan plan.json --content-style history --prepare-assets-only
```

2. Open the printed asset folder under assets/ and inspect contact_sheet.jpg. Each image is scene_001.jpg, scene_002.jpg, etc. Replace a scene image with another image you have the right to use if you prefer a different visual. If you replace an image, edit that scene's credit_and_source entry in asset_manifest.json to preserve the correct creator, licence and source URL. Do not claim an image is CC0/CC BY unless its original source confirms it.

3. Once the entire image set is approved, render with no image-site requests:

```powershell
python cinema.py myscript.txt output.mp4 --style realistic --plan plan.json --content-style history --offline
```

The same library is automatically reused for future renders of the same script and storyboard. If you change the script or a scene's visual query, the affected scene is marked stale and must be prepared again. To use a different local library location, pass --asset-library D:\\CinemaAssets.

You can also use --offline from the start when you have already populated the scene_NNN.jpg files and manifest. Missing assets cause a clear error; the renderer never silently substitutes a different image mid-film.

- You can add your own properly licensed moving clips in media/videos/scene_001.mp4, scene_002.mp4, etc. Their audio is ignored; the engine mixes its own narration/music/SFX.

Install Python dependencies and FFmpeg:

```powershell
python -m pip install -r requirements-cinema.txt
winget install Gyan.FFmpeg
```

Use an existing storyboard:

```powershell
python cinema.py myscript.txt output_realistic.mp4 --style realistic --plan plan.json --content-style history --source auto
```

Run a low-resolution test first:

```powershell
python cinema.py myscript.txt realistic_preview.mp4 --style realistic --plan plan.json --content-style history --preview --silent --nomusic
```

Render 1080p (default) or 720p:

```powershell
python cinema.py myscript.txt output_realistic_1080p.mp4 --style realistic --plan plan.json --content-style history --resolution 1080p
```

Intel graphics: --encoder auto tests whether FFmpeg can initialize Intel Quick Sync (H.264 QSV). It selects QSV only if the runtime test succeeds; otherwise it falls back to CPU libx264. To require QSV, use --encoder h264_qsv. To force CPU encoding, use --encoder libx264.

#### Copyright and YouTube safety

A transformation (crop, filter, colour grade, pan/zoom, captions or narration) does **not** make an unlicensed image yours. Use the original licence terms, preserve the attribution and keep the generated assets manifest. Openverse is a discovery index, not a legal warranty: verify the original source page and licence before publishing. YouTube states that even public-domain/Creative Commons/fair-use routes do not guarantee freedom from Content ID claims or copyright strikes. If a claim appears, use the original source page and saved provenance to review or dispute it only when you have a valid basis.

The default licence filter is intentionally conservative: Public Domain/PDM, CC0 and CC BY only. CC BY requires attribution. CC BY-SA, NC and ND are excluded until their additional conditions can be handled explicitly.

The Openverse API is free to access subject to its terms and rate limits; Openverse may change its terms, so review them before large-scale/commercial API use. No API key is required for ordinary anonymous queries at the time of writing.


### Fully local procedural animation mode (default)

The default renderer is now the local Blender animation backend. It does not request images or footage from websites, and it does not call external image/video-generation APIs:

```powershell
winget install BlenderFoundation.Blender
python cinema.py myscript.txt output_animation.mp4
```

You can also reuse a storyboard:
```powershell
python cinema.py myscript.txt output_animation.mp4 --style animation --plan plan.json
```

The animation backend is fully offline. Its deterministic `cinematic_director.py` reads each scene and assigns a basic action, mood, environment, shot size and camera move without loading an LLM or calling an API. Blender uses reusable low-complexity environment kits (forest, village, battlefield, water and mountains), shot-specific camera framing, simple character travel/gestures and reduced render defaults (960x540 at 15 fps; preview is 640x360). These changes reduce unnecessary work and make scene composition respond to the script. This remains an early procedural animation prototype—not photorealistic character animation: detailed rigging, convincing gait, nuanced facial acting, lip-sync, multiple interacting characters and advanced effects remain future work. It saves a companion .blend project beside the MP4. Set `BLENDER_EXE` if Blender is not on PATH.

LEGO mode remains available with `--style lego`. The old archive-photo workflow is now opt-in only with `--style realistic`; it is not used by the default animation mode. The animation backend does not require online LLM planning; without `--plan`, it splits the supplied script into scene beats locally.

### LEGO mode

```powershell
python cinema.py myscript.txt output.mp4 --style lego
```

The unified entry point delegates to `lego_boost.py`, which enables its improved narration fallback and scene/background upgrades while preserving the existing LEGO engine.

Use a saved LEGO plan:

```powershell
python cinema.py myscript.txt output.mp4 --style lego --plan plan.json
```

Use the faster LEGO rendering setting:

```powershell
python cinema.py myscript.txt output.mp4 --style lego --fast
```

## Plan validation and tests

The shared validator checks the common minimum contract (`title` and non-empty `scenes[].text`) without rewriting renderer-specific scene fields.

Run tests:

```powershell
python -m unittest discover -s tests -v
```

## Realistic-renderer scope and limitations

The free pipeline is image-first: it retrieves licence-filtered archival stills and turns them into cinematic sequences with local movement, grading, transitions, narration, music and sound design. It does not currently generate photorealistic moving footage locally. User-supplied moving clips are supported when their rights are clear. A future local video model would need to be evaluated for Intel hardware before it can be added without cloud fees.

Intel QSV is an optional H.264 encoding acceleration only. It does not generate images or video. Intel QSV is selected only after a real FFmpeg runtime probe; CPU encoding remains the fallback.


## Visual candidate selection

The realistic renderer supports multiple licensed image candidates per scene, a comparison contact sheet, a persistent manual selection file, and offline rendering. See [VISUAL_SELECTION.md](VISUAL_SELECTION.md) for the complete workflow.

## Cinematic documentary pipeline (`--style cinematic`)

Story-driven pipeline: **story intelligence -> deterministic frame clock -> visual stage -> PNG frame capture -> FFmpeg -> audio mux -> MP4**.
The default cinematic renderer uses a local headless Chromium Canvas stage controlled by Playwright with `--look archive`. The legacy Pillow renderer remains available with `--renderer pillow` for the Canva/classic looks and local Stable Diffusion/OpenVINO keyframes.

```
pip install -r requirements-cinematic.txt
python cinema.py script.txt out.mp4 --style cinematic --cinematic-res 720p --look cinematic
python cinematic_pipeline.py script.txt out.mp4 --resolution 1080p   # direct CLI
```
- `pipeline/story.py`: characters, pronoun/location/time/emotion continuity, events.
- `pipeline/director.py`: story-aware scene selection, shots, camera moves and frame-exact timing. Metric counters and animated statistical charts have been removed from scene classification and both legacy visual renderers; numeric facts remain in narration and captions. The `--look cinematic` profile converts remaining infographic layouts into cinematic story scenes.
- `pipeline/visual_profiles.py`: isolated, presentation-only cinematic visual policy. It does not modify source scripts, facts, narration, shot order or timing.
- Rendering uses at most eight worker processes and never starts more workers than available logical CPUs. More RAM improves headroom, but does not create additional CPU cores. `CINEMA_WORKERS=6` can be used to test a lower worker count; requests above the safe cap are clamped.
- `pipeline/docu.py`: parallax landscapes, rim-lit actors, particles, lower-thirds, karaoke captions, filmic grade, dissolves.
- `pipeline/audio.py`: edge-tts narration (synced durations), generative score, SFX, ducked mix, SRT + muxed MP4.
- Put photos at `media/scene_001.jpg` ... to use Ken-Burns photo plates instead of procedural art.

### 75/25 AI-generated scene plates (no input images required)

`--split75` automatically generates original scene artwork from the script with the already-cached local Stable Diffusion 1.5 OpenVINO model. You do **not** need to provide any images, browse stock sites, or use a paid API. The left 75% is the generated scene illustration; the right 25% is a readable concept sidebar extracted from that scene's narration. The same final plate is consumed by the browser Canvas or Pillow renderer, with camera movement, labels and captions layered above it.

Install the optional local inference dependencies once (the model itself must already be present in the Hugging Face cache):

```powershell
python -m pip install -r requirements-neural.txt
```

Then run directly, without creating an `art` folder or supplying images:

```powershell
python cinema.py myscript.txt output.mp4 --style cinematic --split75 --cinematic-res 720p
```

The default is CPU inference at 12 steps for a more complete image than a 4-step smoke test. Increase detail with `--split75-steps 16` or `--split75-steps 20`; lower it only for quick tests. The generator resolves a local model snapshot under `models/huggingface`, the standard Hugging Face cache, or the existing `Documents/spec_engine_files_publish/models/huggingface` cache; it runs with local-only loading and never downloads model weights. Generated source images are cached under `cinema_work/<script>_<id>/split75_source_art/`, composites and prompts under `cinema_work/<script>_<id>/split75_plates/`, and subsequent runs reuse existing scene images. You can optionally supply some of your own images using `--split75-art path`; only missing numbered scenes are generated.

Standalone generation + composition is also available:

```powershell
python split75.py myscript.txt --art art --out media --steps 12
```

That command writes source illustrations to `art/`, composites to `media/`, and prompts to `art/prompts.txt`. It accepts storyboard plans containing either scene objects (`text` / `narration`) or plain strings.
- Work files (shot plan, story bible, audio) are written to `cinema_work/<script>/`.

### Deterministic browser frame renderer

Install Node.js LTS, then install the browser renderer once:

```powershell
npm install --prefix web_renderer
npx --prefix web_renderer playwright install chromium
```

Run the normal cinematic command (browser renderer is the default):

```powershell
python cinema.py myscript.txt output.mp4 --style cinematic --cinematic-res 720p --look cinematic
```

Use `--renderer pillow` to select the legacy Python frame renderer. The browser renderer sets an integer frame index for every draw, captures one PNG per frame, streams frames to FFmpeg, then reuses the existing audio mix and subtitle mux. It does not use requestAnimationFrame, real-time CSS transitions, Date.now(), or unseeded per-frame randomness. The Canvas stage uses original procedural visuals and does not fetch stock images or footage. Each script/storyboard receives a content-addressed production workspace and production identity, so a changed script or plan gets fresh character designs and does not reuse the prior script's shot plan or narration cache. Within one production, named characters retain deterministic visual traits across scenes while their poses/gestures respond to walk, run, speak, react, discover, observe and fall actions. The browser stage now varies forest, village, water, interior, battlefield and landscape environments. This is a stylized 2D procedural character renderer—not Stable Diffusion character art, a full 3D rig, photorealism or frame-interpolated AI video. For local OpenVINO keyframes, use the Pillow renderer ( --renderer pillow --neural-images ); exact character identity across independently generated keyframes is not guaranteed.

## Per-script master spec (`--spec`, opt-in)

A rule-based (no AI model, stdlib only) layer that gives every script its own cast look. It detects era, region, role and gender from the script with lookup tables in `config/spec_tables.json`, builds each character's skin, hair, clothing colours, hat and long-garment style, and records a fingerprint in `cinema_work/spec_registry.json` so no two scripts share a look. Without `--spec` nothing changes.

```powershell
python cinema.py myscript.txt out.mp4 --style cinematic --renderer browser --cinematic-res 720p --spec
python cinema.py myscript.txt test.mp4 --style cinematic --renderer browser --cinematic-res preview --max-scenes 3 --silent --nomusic --spec   # quick check
python -m pipeline.spec_engine myscript.txt --out spec_out --no-register                                                                         # spec only, no render
```

- Output per run: `cinema_work/<script>_<id>/spec.json` and `master_spec.md` (style lock + a prompt block per character).
- Cast names come from the story stage. List characters in `plan.json` (`"characters": [{"name": "..."}]`) for better coverage.
- Cast styles are drawn by the fast browser renderer only. Grow the engine by editing the tables (eras, regions, roles, first names), not code.
