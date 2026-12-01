"""Script-grounded visual direction.

This module deliberately avoids a fixed shot cycle. It extracts concrete visual evidence
from each narration beat and chooses a composition that explains that beat. It is a
local deterministic director: it never invents named people, dates, or places.
"""
from __future__ import annotations

import re
from typing import Any

# Terms are deliberately broad and editable. Add domain vocabulary here instead of
# hard-coding another renderer or importing a different cinema project's structure.
_OBJECTS = (
    ("engine", r"\bengine|motor|piston|cylinder|combustion|crankshaft|steam engine\b"),
    ("car", r"\bcar|automobile|vehicle|motorcar|wheel\b"),
    ("train", r"\btrain|railway|locomotive|railroad|track\b"),
    ("ship", r"\bship|boat|vessel|liner|steamer|sailor|sailing\b"),
    ("plant", r"\bplant|leaf|leaves|root|seed|herb|coca|crop|flower\b"),
    ("bottle", r"\bbottle|vial|medicine|drug|cocaine|powder|chemist|pharmacy|apothecary\b"),
    ("book", r"\bbook|letter|journal|record|document|patent|wrote|manuscript\b"),
    ("map", r"\bmap|route|journey|border|territory|continent|expedition\b"),
    ("tool", r"\btool|hammer|anvil|wrench|lever|gear|machine|device|instrument\b"),
    ("fire", r"\bfire|flame|burn|fuel|coal|oil lamp|spark\b"),
    ("food", r"\bfood|grain|bread|corn|maize|wheat|meal|cook|harvest\b"),
    ("money", r"\bmoney|coin|currency|price|payment|market|trade|merchant\b"),
    ("building", r"\bhouse|home|factory|workshop|laboratory|school|church|temple|castle|hospital\b"),
    ("person", r"\bfarmer|worker|chemist|doctor|scientist|engineer|inventor|king|queen|soldier|villager|people|family\b"),
)
_LOCATIONS = (
    ("interior", r"\binside|room|house|home|workshop|factory|laboratory|lab|pharmacy|apothecary|classroom|kitchen|office|hospital\b"),
    ("battlefield", r"\bbattle|war|army|soldier|siege|troops|front line\b"),
    ("water", r"\bsea|ocean|river|lake|coast|harbour|harbor|port|ship|boat|vessel\b"),
    ("forest", r"\bforest|woods|jungle|grove|rainforest\b"),
    ("village", r"\bvillage|town|city|street|market|square|neighbourhood|neighborhood\b"),
    ("mountain", r"\bmountain|mountains|andes|andean|ridge|peak|highland|valley|terrace\b"),
    ("graveyard", r"\bgraveyard|cemetery|tomb|burial|grave\b"),
    ("desert", r"\bdesert|dune|oasis|arid\b"),
    ("railway", r"\bstation|railway|railroad|platform|train yard\b"),
)
_ACTIONS = (
    ("discover", r"\bdiscover(?:ed|s|ing)?|notice(?:d|s)?|find(?:s|ing)?|found|uncover(?:ed|s)?|recognis(?:e|ed)|recogniz(?:e|ed)\b"),
    ("harvest", r"\bharvest(?:ed|s|ing)?|pick(?:ed|s)?|pluck(?:ed|s)?|gather(?:ed|s|ing)?|collect(?:ed|s|ing)?|dig(?:s|ging)?|mine(?:d|s)?\b"),
    ("prepare", r"\bprepare(?:d|s|ing)?|mix(?:ed|es|ing)?|grind(?:s|ing)?|crush(?:ed|es|ing)?|boil(?:ed|s|ing)?|brew(?:ed|s|ing)?|process(?:ed|es|ing)?\b"),
    ("build", r"\bbuild(?:s|ing)?|built|construct(?:ed|s|ing)?|assemble(?:d|s|ing)?|manufactur(?:e|ed|es|ing)\b"),
    ("test", r"\btest(?:ed|s|ing)?|experiment(?:ed|s|ing)?|measure(?:d|s|ing)?|observ(?:e|ed|es|ing)|examin(?:e|ed|es|ing)\b"),
    ("travel", r"\btravel(?:ed|led|s|ling|ing)?|journey(?:ed|s)?|cross(?:ed|es|ing)?|sailed|voyage(?:d|s)?|march(?:ed|es|ing)?\b"),
    ("trade", r"\btrade(?:d|s|ing)?|sell(?:s|ing)?|sold|buy(?:s|ing)?|bought|exchange(?:d|s|ing)?|transport(?:ed|s|ing)?\b"),
    ("treat", r"\btreat(?:ed|s|ing)?|heal(?:ed|s|ing)?|cure(?:d|s|ing)?|administer(?:ed|s|ing)?|prescrib(?:e|ed|es)\b"),
    ("write", r"\bwrite|wrote|written|record(?:ed|s|ing)?|document(?:ed|s|ing)?|publish(?:ed|es|ing)?\b"),
    ("fight", r"\bfight|fought|attack(?:ed|s|ing)?|defend(?:ed|s|ing)?|invad(?:e|ed|es|ing)|battle(?:d|s|ing)?\b"),
    ("fall", r"\bfell|fall(?:s|ing)?|collapse(?:d|s|ing)?|sink|sank|drown(?:ed|s|ing)?|crash(?:ed|es|ing)?\b"),
    ("run", r"\brun|ran|flee|fled|escape(?:d|s|ing)?|rush(?:ed|es|ing)?\b"),
    ("speak", r"\bsay|said|tell|told|ask|asked|announce(?:d|s)?|warn(?:ed|s|ing)?|explain(?:ed|s|ing)?\b"),
)
_ABSTRACT = re.compile(r"\b(?:why|how it works|principle|theory|caused|consequence|result|impact|effect|therefore|because|as a result|over time|changed everything|process|mechanism|system|energy|pressure|force|chemical reaction)\b", re.I)
_CLOSE = re.compile(r"\b(?:tiny|microscopic|inside|cross.section|detail|texture|surface|under a microscope|at the heart|close up)\b", re.I)
_WIDE = re.compile(r"\b(?:across|throughout|spread|region|continent|kingdom|empire|coastline|landscape|crowd|thousands|army|fleet|migration)\b", re.I)


def _first(rules, text, default=None):
    for value, pattern in rules:
        if re.search(pattern, text, re.I):
            return value
    return default


def _objects(text: str) -> list[str]:
    hits = []
    for name, pattern in _OBJECTS:
        m = re.search(pattern, text, re.I)
        if m:
            hits.append((m.start(), name, m.group(0)))
    hits.sort(key=lambda x: x[0])
    return list(dict.fromkeys(x[1] for x in hits))


def _archetype(text: str, subject: str | None, action: str | None, location: str, previous: str | None) -> str:
    # Content drives the choice; the previous shot is only a tie-breaker.
    if _CLOSE.search(text):
        choice = "close"
    elif subject and subject not in ("person", "building") and action in ("harvest", "prepare", "build", "test", "trade"):
        choice = "object"
    elif _ABSTRACT.search(text) and not (action in ("harvest", "prepare", "build", "travel", "fight", "treat")):
        choice = "concept"
    elif _WIDE.search(text) or location in ("water", "battlefield", "mountain", "desert", "forest", "village", "railway"):
        choice = "wide"
    elif action or subject == "person":
        choice = "medium"
    elif subject:
        choice = "object"
    else:
        choice = "concept"
    if choice == previous:
        # Choose a second composition only when the narration supports it.
        if choice == "medium" and subject and subject not in ("person", "building"):
            return "object"
        if choice == "object" and action:
            return "medium"
        if choice == "wide" and subject and subject not in ("person", "building"):
            return "object"
        if choice == "concept" and location != "landscape":
            return "wide"
    return choice


def enrich(segs: list[dict[str, Any]], seed: int | None = None) -> list[dict[str, Any]]:
    """Attach grounded, per-beat visual direction without changing narration or timing."""
    out: list[dict[str, Any]] = []
    previous_archetype = None
    previous_location = None
    for index, original in enumerate(segs):
        s = dict(original)
        text = str(s.get("text", "")).strip()
        objects = _objects(text)
        subject = objects[0] if objects else ("person" if re.search(r"\b(?:he|she|they|people|man|woman|worker|farmer|doctor|scientist|inventor)\b", text, re.I) else None)
        location = _first(_LOCATIONS, text)
        # Carry a setting only across adjacent beats in the same parent paragraph.
        if location is None and s.get("parent") == (out[-1].get("parent") if out else None):
            location = previous_location
        location = location or "landscape"
        action = _first(_ACTIONS, text)
        if action is None:
            action = str(s.get("action") or "observe")
        archetype = _archetype(text, subject, action, location, previous_archetype)
        # Keep the renderer's supported action vocabulary while retaining the precise verb separately.
        render_action = {
            "harvest": "discover", "prepare": "discover", "build": "discover", "test": "discover",
            "travel": "walk", "trade": "speak", "treat": "speak", "write": "speak",
            "fight": "run", "fall": "fall", "run": "run", "speak": "speak", "discover": "discover",
        }.get(action, str(s.get("action") or "observe"))
        s.update({
            "visual_subject": subject or "the central idea in the narration",
            "visual_objects": objects[:3],
            "visual_action": action,
            "visual_location": location,
            "visual_archetype": archetype,
            "visual_mode": "concept" if archetype == "concept" else "story",
            "visual_description": (
                f"{' / '.join(objects[:3]) if objects else 'the specific idea described'}; "
                f"{action.replace('_', ' ')}; {location.replace('_', ' ')}; "
                f"composition={archetype}; narration={text}"
            ),
            "location": location,
            "action": render_action,
        })
        previous_archetype, previous_location = archetype, location
        out.append(s)
    return out
