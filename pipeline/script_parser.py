"""Small local text normalization helpers used by the cinematic pipeline."""
from __future__ import annotations
import re


def clean(raw: str) -> tuple[str, str]:
    lines = [re.sub(r"\s+", " ", line).strip() for line in raw.replace("\r", "").splitlines()]
    lines = [line for line in lines if line]
    title = lines[0].lstrip("#").strip() if lines else ""
    if title.lower().startswith(("title:", "title -")):
        title = title.split(":", 1)[-1].split("-", 1)[-1].strip()
    return title[:120], "\n".join(lines)
