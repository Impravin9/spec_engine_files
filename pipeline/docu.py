"""Legacy Pillow frame renderer (--renderer pillow). Optional local Stable Diffusion/OpenVINO keyframes."""
from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

PAL = {"fear": ((16, 27, 50), (38, 61, 84)), "joy": ((55, 107, 117), (231, 182, 109)),
       "sadness": ((16, 29, 54), (69, 93, 120)), "anger": ((33, 21, 34), (103, 52, 58)),
       "curiosity": ((20, 44, 58), (57, 123, 120)), "determined": ((23, 38, 59), (82, 97, 109))}
SKIN = ((185, 111, 77), (211, 154, 109), (127, 156, 170), (199, 178, 139))


def _font(size):
    for f in ("arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            continue
    return ImageFont.load_default()


class DocuRenderer:
    def __init__(self, plan, W, H, fps, output_size=None, neural_images=False, neural_cache_dir=None,
                 neural_model="echarlaix/stable-diffusion-v1-5-openvino", neural_device="CPU", neural_steps=16,
                 model_cache_dir="models/huggingface", watermark=None, log=print):
        self.shots, self.W, self.H, self.fps = plan["shots"], W, H, fps
        self.out_size = output_size or (W, H)
        self.neural = neural_images
        self.cache = Path(neural_cache_dir or "cinema_work/neural_assets")
        self.model, self.device, self.steps, self.mcache, self.log = neural_model, neural_device, neural_steps, model_cache_dir, log
        self._pipe = None
        self.wm = None
        if watermark:
            w = Image.open(watermark).convert("RGBA")
            h = max(8, int(H * .09)); self.wm = w.resize((max(1, int(w.width * h / w.height)), h))
        self._img: dict[int, Image.Image | None] = {}
        self.font, self.small = _font(max(14, H // 28)), _font(max(12, H // 36))

    def _plate(self, s):
        if s["id"] in self._img:
            return self._img[s["id"]]
        img = None
        if s.get("plate") and Path(s["plate"]).is_file():
            img = Image.open(s["plate"]).convert("RGB")
        elif self.neural and s.get("kind", "story") == "story":
            # Generate an original plate for every distinct narrated beat. The old
            # establish/reveal gate never matched the director's wide/medium/object/
            # concept/close archetypes, so neural generation was effectively disabled.
            img = self._generate(s)
        self._img[s["id"]] = img.resize((self.W, self.H)) if img else None
        return self._img[s["id"]]

    def _generate(self, s):
        self.cache.mkdir(parents=True, exist_ok=True)
        narration = " ".join(str(s.get("text") or "").split())
        visual_type = str(s.get("visual_type") or "landscape").replace("_", " ")
        direction = " ".join(str(s.get("visual_direction") or "").split())
        location = str(s.get("location") or "").replace("_", " ")
        mood = str(s.get("emotion") or "documentary")
        # Narration is the factual anchor; direction supplies composition, not new facts.
        prompt = (
            "Create one original, richly detailed 16:9 archival documentary illustration. "
            f"Exact visual subject: {visual_type}. Scene direction: {direction}. "
            f"Depict this specific narrated moment accurately: {narration}. "
            f"Setting: {location}. Atmosphere: {mood}. "
            "Distinct scene composition, strong foreground midground and background, "
            "period-appropriate materials, carefully researched-looking visual details, "
            "painterly editorial illustration, cinematic natural lighting, subtle aged-paper palette. "
            "No collage template, no repeated evidence-card layout, no infographic, "
            "no labels, no lettering, no captions, no watermark."
        )
        negative = (
            "text, letters, words, watermark, logo, generic infographic, scrapbook frame, "
            "repeated template, unrelated objects, invented people, extra limbs, blurry, low detail"
        )
        cache_key = hashlib.sha1(
            f"{prompt}|{negative}|{self.model}|{self.steps}".encode("utf-8")
        ).hexdigest()[:20]
        f = self.cache / f"{cache_key}.png"
        if f.exists():
            return Image.open(f).convert("RGB")
        try:
            if self._pipe is None:
                from optimum.intel import OVStableDiffusionPipeline
                self._pipe = OVStableDiffusionPipeline.from_pretrained(self.model, cache_dir=self.mcache, compile=False)
                self._pipe.to(self.device); self._pipe.reshape(batch_size=1, height=512, width=512, num_images_per_prompt=1)
                self._pipe.compile()
            img = self._pipe(
                prompt, negative_prompt=negative, height=512, width=512,
                num_inference_steps=self.steps,
            ).images[0]
            img.save(f)
            self.log(f"[pillow] generated scene artwork: {s.get('id')} / {visual_type}")
            return img
        except Exception as exc:
            raise RuntimeError(
                "Local neural artwork generation failed for shot "
                f"{s.get('id')} ({visual_type}): {type(exc).__name__}: {exc}. "
                "No generic fallback was substituted. Check requirements-neural.txt, "
                "the model cache, and the selected OpenVINO device."
            ) from exc

    def frame(self, f):
        s = next((v for v in self.shots if v["frame_start"] <= f < v["frame_start"] + v["frames"]), self.shots[-1])
        W, H = self.W, self.H
        plate = self._plate(s)
        if plate:
            im = plate.copy()
        else:
            top, bot = PAL.get(s.get("emotion"), PAL["determined"])
            im = Image.new("RGB", (W, H)); d = ImageDraw.Draw(im)
            for y in range(0, H, 4):
                k = y / H
                d.rectangle([0, y, W, y + 4], fill=tuple(int(a + (b - a) * k) for a, b in zip(top, bot)))
            d.polygon([(0, H), (0, H * .65), (W * .3, H * .5), (W * .6, H * .66), (W, H * .55), (W, H)], fill=(30, 45, 60))
        d = ImageDraw.Draw(im)
        cast = [c for c in s.get("characters") or [] if c]
        for k, name in enumerate(cast[:3]):
            h = int(hashlib.md5(name.encode()).hexdigest(), 16)
            cx, base, r = int(W * (.5 + (k - (min(3, len(cast)) - 1) / 2) * .19)), int(H * .82), int(H * .06)
            d.rounded_rectangle([cx - r, base - r * 3, cx + r, base], r // 2, fill=SKIN[h % 4])
            d.ellipse([cx - r * .8, base - r * 4.2, cx + r * .8, base - r * 2.6], fill=SKIN[(h >> 3) % 4])
        words, rows, line = s["text"].split(), [], ""
        for w in words:
            t = (line + " " + w).strip()
            if d.textlength(t, font=self.font) > W * .8 and line:
                rows.append(line); line = w
            else:
                line = t
        rows.append(line)
        d.rectangle([W * .06, H * .78, W * .94, H * .78 + H * .045 * (len(rows[:3]) + .6)], fill=(6, 10, 20))
        for i, row in enumerate(rows[:3]):
            d.text((W * .08, H * .79 + i * H * .045), row, fill=(255, 255, 255), font=self.font)
        if self.wm:
            m = int(H * .025)
            im.paste(self.wm, (W - self.wm.width - m, H - self.wm.height - m), self.wm)
        return im

    def render(self, video, ffmpeg, log=print):
        total = self.shots[-1]["frame_start"] + self.shots[-1]["frames"]
        cmd = [ffmpeg, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{self.W}x{self.H}", "-r", str(self.fps),
               "-i", "-", "-vf", f"scale={self.out_size[0]}:{self.out_size[1]}", "-c:v", "libx264", "-preset", "veryfast",
               "-crf", "18", "-pix_fmt", "yuv420p", str(video)]
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
        try:
            for f in range(total):
                p.stdin.write(self.frame(f).tobytes())
        finally:
            p.stdin.close(); p.wait()
        if p.returncode:
            raise RuntimeError("FFmpeg failed while encoding Pillow frames")
