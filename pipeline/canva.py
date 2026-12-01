"""Canva-style look (legacy Pillow renderer): same engine, brighter palette."""
from . import docu
from .docu import DocuRenderer


class CanvaRenderer(DocuRenderer):
    def __init__(self, *a, **k):
        k.pop("neural_images", None)
        super().__init__(*a, **k)
        docu.PAL.update({e: ((250, 214, 165), (255, 140, 120)) for e in ("joy", "curiosity", "determined")})
