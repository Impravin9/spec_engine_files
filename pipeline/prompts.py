"""Per-shot AI image prompts (Editor-Hub master-spec template) + reference-image prompts per character."""
from __future__ import annotations

from typing import Any

from .spec_engine import STYLE

NEGATIVE = ("photorealistic, 3D render, anime, noses on characters, shaded skin, extra fingers, text or letters in image, "
            "logos, watermarks, inconsistent character design, crowded cluttered frame, character outfit reused from previous video")
ENV = {"forest": "dense forest with tall trees, undergrowth and a winding path",
       "village": "village square with timber-framed houses, cobblestones, lamps and small town details",
       "water": "open water with waves, a distant shoreline and the sky",
       "interior": "cozy interior with wooden shelves, bottles, an oil lamp and a window",
       "battlefield": "open battlefield with banners, smoke and churned earth",
       "landscape": "wide landscape with ridgelines, terraces, a path and scattered plants"}
CAM = {"wide": "wide establishing shot", "medium": "medium acting shot", "close": "tight close-up of the key visual detail, not automatically a face",
       "object": "close-up of the key object", "concept": "big symbol / concept slide"}


def _mood(s: dict[str, Any]) -> str:
    if s.get("time_of_day") == "night":
        return "night lighting, cold desaturated blue-grey with a small warm lamp glow"
    if s.get("time_of_day") == "dusk":
        return "dusk lighting, purple and orange sky"
    if s.get("emotion") in ("fear", "sadness", "anger"):
        return "cold desaturated blue-grey lighting, grey sky"
    return "warm gold and orange golden-hour lighting, soft sky blues"


def build(spec: dict[str, Any], shots: list[dict[str, Any]]) -> dict[str, Any]:
    cast = spec.get("cast", {})
    era, region = spec.get("era", "").replace("_", " "), (spec.get("region") or "").replace("_", " ")
    out = []
    for s in shots:
        kind, arch = s.get("kind", "story"), s.get("archetype", "medium")
        names = ([n for n in (s.get("characters") or []) if n in cast] or ([s["subject"]] if s.get("subject") in cast else [])) if s.get("visual_type") == "portrait" else []
        blocks = " ".join(cast[n]["block"] for n in dict.fromkeys(names))
        if kind == "hook":
            body = f"{blocks} Big question mark beside the protagonist, hand on chin, confused. Blank cream whiteboard background."
        elif kind == "timeline":
            body = ("Blank cream whiteboard background, long timeline arrow with 4-5 small stick figures in different "
                    "era costumes (stone age fur, toga, medieval tunic, top hat, modern jacket).")
        elif kind == "outro":
            body = ("Blank cream background, arrow pointing to a blank video thumbnail frame, red Subscribe button with bell, "
                    "separate mascot character with messy hair and dhoti waving.")
        elif arch in ("object", "concept"):
            body = (f"{blocks} Large {'object' if arch == 'object' else 'symbols, = sign, arrows and question marks'} for: "
                    f"\"{s.get('text', '')}\". Blank cream whiteboard background, background mode B.")
        else:
            body = (f"{blocks} Environment: {ENV.get(s.get('location'), ENV['landscape'])}, {era} era, {region} setting. "
                    f"Action: {s.get('action', 'observe')}, emotion: {s.get('emotion', 'neutral')}, for: \"{s.get('text', '')}\". "
                    f"{_mood(s)}. Detailed painterly cartoon scene, background mode A.")
        direction = s.get("visual_direction", "")
        if kind == "story" and direction:
            body = f"{blocks} {direction}. Narration reference: {s.get('text', '')}."
        prompt = f"{STYLE} {body} Camera: {CAM.get(arch, 'medium acting shot')}, eye level. 16:9, no text, no logos, no watermark."
        out.append({"shot": s["id"], "kind": kind, "start": round(s.get("start", 0), 2), "label": s.get("label", ""),
                    "text": s.get("text", ""), "visual_type": s.get("visual_type", ""), "visual_direction": direction, "prompt": prompt, "negative": NEGATIVE})
    refs = [{"name": n, "prompt": f"{STYLE} {c['block']} Full body, neutral pose, blank cream background. 16:9, no text, no logos, no watermark.",
             "negative": NEGATIVE} for n, c in cast.items() if "alias_of" not in c]
    return {"title": spec.get("title"), "references": refs, "shots": out}


def render_markdown(d: dict[str, Any]) -> str:
    L = [f"# Image prompts: {d['title']}", "", f"Negative prompt (all shots): {NEGATIVE}", "", "## Character reference images", ""]
    for r in d["references"]:
        L += [f"### {r['name']}", r["prompt"], ""]
    L += ["## Shots", ""]
    for s in d["shots"]:
        L += [f"### Shot {s['shot']} ({s['start']}s, {s['kind']})" + (f" label: {s['label']}" if s["label"] else ""),
              f"Voice: {s['text']}" if s["text"] else "", s["prompt"], ""]
    return "\n".join(L)
