"""Narrative-first visual adaptation for cinematic scenes.

This module chooses a visual treatment from what a narration beat is doing,
not from a global theme or a repeated template. It deliberately returns the
existing renderer archetype vocabulary so it can be introduced without
replacing the Spec Engine or renderer adapters.
"""
from __future__ import annotations

import re
from typing import Any

_RULES = (
    ("split_comparison", "compare", (r"\b(?:whereas|while|unlike|compared with|compared to|versus|vs\.?|on the other hand|in contrast)\b",)),
    ("animated_chart", "quantify", (r"\b(?:increased|increases|increasing|grew|growth|declined|decreased|fell|rose|doubled|tripled|percent|percentage|rate|ratio|reached)\b",)),
    ("historical_timeline", "sequence", (r"\b(?:in \d{3,4}|by \d{3,4}|before|after|years later|decades later|eventually|over time|first|next|finally)\b",)),
    ("document_zoom", "evidence", (r"\b(?:document|documents|report|study|letter|record|records|law|treaty|declaration|evidence|archive|file|testimony|according to)\b",)),
    ("concept_flow", "explain", (r"\b(?:because|therefore|causes?|caused|leads? to|result(?:ed)? in|as a result|process|system|mechanism|works by|which means)\b",)),
    ("kinetic_quote", "quote", (r'["“][^"”]{10,}["”]',)),
    ("ken_burns_visual", "humanize", (r"\b(?:family|mother|father|child|children|worker|workers|farmer|people|person|woman|women|man|men|crowd|villagers|citizens|soldier|soldiers|survivor)\b",)),
    ("ken_burns_visual", "establish", (r"\b(?:city|village|forest|mountain|river|ocean|country|landscape|capital|coast|desert|island|factory|school|hospital)\b",)),
    ("concept_flow", "reveal", (r"\b(?:hidden|beneath|inside|revealed|exposed|discovered|uncovered|secret|underneath)\b",)),
)

_COMPILED = [(arch, intent, tuple(re.compile(p, re.I) for p in pats)) for arch, intent, pats in _RULES]
_FALLBACKS = {
    "split_comparison": ("ken_burns_visual", "concept_flow"),
    "animated_chart": ("ken_burns_visual", "concept_flow"),
    "historical_timeline": ("ken_burns_visual", "document_zoom"),
    "document_zoom": ("ken_burns_visual", "concept_flow"),
    "concept_flow": ("ken_burns_visual", "split_comparison"),
    "kinetic_quote": ("ken_burns_visual", "document_zoom"),
    "ken_burns_visual": ("concept_flow", "historical_timeline"),
}


def _matches(patterns: tuple[re.Pattern[str], ...], text: str) -> int:
    return sum(1 for pattern in patterns if pattern.search(text))


def adapt_scenes(scenes: list[dict[str, Any]], *, max_repeat: int = 1) -> tuple[list[dict[str, Any]], list[str]]:
    """Return enriched scene copies and renderer-compatible archetypes.

    Semantic intent wins first. Repetition is only broken when an alternative
    treatment is plausible; scene text and story facts are never rewritten.
    """
    enriched: list[dict[str, Any]] = []
    archetypes: list[str] = []
    recent: list[str] = []

    for index, source in enumerate(scenes):
        text = str(source.get("text", "")).strip()
        scored: list[tuple[int, int, str, str]] = []
        for priority, (arch, intent, patterns) in enumerate(_COMPILED):
            score = _matches(patterns, text)
            if score:
                scored.append((score, -priority, arch, intent))

        if scored:
            score, _, chosen, intent = max(scored)
            reason = f"{intent}: matched {score} narrative cue(s)"
        else:
            chosen, intent = "ken_burns_visual", "humanize"
            reason = "default story beat: use a contextual scene rather than an information card"

        # Do not let one keyword family lock the whole film into one visual.
        # Switch only to a treatment compatible with the current semantic intent.
        same_count = 0
        for previous in reversed(recent):
            if previous != chosen:
                break
            same_count += 1
        if same_count >= max_repeat:
            alternatives = _FALLBACKS.get(chosen, ())
            alternative = next((a for a in alternatives if a != (recent[-1] if recent else None)), None)
            if alternative:
                original = chosen
                chosen = alternative
                reason += f"; repetition guard changed {original} to {chosen}"

        item = dict(source)
        item["visual_intent"] = intent
        item["visual_archetype"] = chosen
        item["visual_reason"] = reason
        item["visual_beat_index"] = index
        item["visual_change_required"] = index == 0 or chosen != archetypes[-1] or intent != enriched[-1].get("visual_intent")
        enriched.append(item)
        archetypes.append(chosen)
        recent.append(chosen)

    return enriched, archetypes
