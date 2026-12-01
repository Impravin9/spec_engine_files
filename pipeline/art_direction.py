"""Narration-grounded visual subject classification for distinct illustrated shots.

This module is deliberately deterministic and dependency-free: it plans original
vector/Canvas artwork locally and never inserts a character unless story analysis
has established that a person is actually present in the current beat.
"""
from __future__ import annotations

import re

_RULES = (
    ("aircraft", r"\b(?:aircraft|airplane|aeroplane|plane|flight|pilot|airport|jet|boeing)\b"),
    ("ship", r"\b(?:ship|vessel|boat|liner|steamer|ferry|submarine|captain|sailor)\b"),
    ("map_route", r"\b(?:route|journey|travel|across|border|territory|island|continent|country|map|location|destination)\b"),
    ("satellite", r"\b(?:satellite|orbit|radar|signal|tracking|communication|transmission|gps)\b"),
    ("document", r"\b(?:letter|document|record|report|file|archive|diary|journal|telegram|manifest|evidence|proof|wrote|written)\b"),
    ("machine", r"\b(?:engine|machine|motor|factory|industrial|mechanism|gear|invention|device|technology|built|invented)\b"),
    ("medical", r"\b(?:medicine|medical|doctor|hospital|disease|drug|cocaine|pharmacy|treatment|poison|pill|bottle)\b"),
    ("nature", r"\b(?:forest|tree|plant|leaf|animal|wildlife|jungle|river|mountain|volcano|earthquake|climate|ecosystem)\b"),
    ("architecture", r"\b(?:building|house|castle|palace|temple|church|bridge|tower|city|village|street|architecture)\b"),
    ("battle", r"\b(?:battle|war|army|soldier|weapon|siege|invasion|attack|military|troops|frontline)\b"),
    ("science", r"\b(?:experiment|research|scientist|theory|physics|chemistry|biology|molecule|atom|laboratory|discovery)\b"),
    ("portrait", r"\b(?:he said|she said|his face|her face|looked at|smiled|cried|shouted|leader|king|queen|president)\b"),
)

def classify_visual(text: str, characters=None, location: str = "") -> str:
    """Return the strongest concrete visual subject; 'portrait' requires a person cue."""
    value = str(text or "")
    low = value.lower()
    if characters:
        # A named person is not enough to force a portrait: prefer the scene's action/object.
        person_cue = re.search(r"\b(?:said|spoke|asked|looked|smiled|cried|walked|ran|stood|held|carried|faced|met)\b", low)
        if person_cue:
            return "portrait"
    for name, pattern in _RULES:
        if name == "portrait" and not re.search(pattern, low):
            continue
        if re.search(pattern, low):
            return name
    loc = str(location or "").lower()
    if "water" in loc:
        return "seascape"
    if "forest" in loc:
        return "nature"
    if "battle" in loc:
        return "battle"
    if "interior" in loc or "village" in loc:
        return "architecture"
    return "landscape"

def visual_direction(text: str, visual_type: str, archetype: str, has_character: bool) -> str:
    """Human-readable shot intent stored with the shot plan for auditability."""
    subjects = {
        "aircraft": "hero aircraft illustration with altitude, cloud layers and directional flight path",
        "ship": "ship profile with waterline, wake, horizon and maritime evidence details",
        "map_route": "topographic map illustration with a precise route, terrain and location pins",
        "satellite": "orbital satellite illustration with signal beams and a curved planetary horizon",
        "document": "large archival document or evidence artefact with readable visual hierarchy",
        "machine": "mechanical cutaway or exploded-view illustration with moving components",
        "medical": "period-appropriate medical artefacts and a carefully staged scientific still life",
        "nature": "layered natural environment with a distinctive plant, animal or geological subject",
        "architecture": "architectural illustration with foreground, structure and atmospheric depth",
        "battle": "historical battlefield panorama focused on terrain, formations and smoke",
        "science": "scientific illustration with a central specimen, orbiting details and diagrammatic layers",
        "portrait": "character-led acting composition, only for the person explicitly involved in this beat",
        "seascape": "wide maritime landscape with horizon, waves and atmospheric light",
        "landscape": "distinctive location illustration with foreground framing and layered depth",
    }
    subject = subjects.get(visual_type, subjects["landscape"])
    framing = {"wide": "wide cinematic composition", "medium": "balanced editorial composition",
               "object": "macro close-up of the key artefact", "concept": "symbolic visual metaphor",
               "close": "tight detail crop"}.get(archetype, "cinematic composition")
    if visual_type == "portrait":
        people = "draw the explicitly named person" if has_character else "draw one historically appropriate generic person because the narration describes a person-led moment"
    else:
        people = "no people, no human silhouettes, no mascot"
    return f"{subject}; {framing}; {people}; visual subject: {str(text or '').strip()}"
