from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from pipeline.split75 import load_scenes, render_plates
from pipeline.director import build_shots


class Split75Tests(unittest.TestCase):
    def test_script_uses_engine_scene_grouping(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "story.txt"
            script.write_text(
                "THE NORTH ATLANTIC\n"
                "A research vessel crosses the ocean. The crew scans the horizon. "
                "A storm gathers over the water.\n\n"
                "At dawn, the radar operator detects a signal.",
                encoding="utf-8",
            )
            scenes = load_scenes(script)
            self.assertEqual(len(scenes), 2)
            self.assertIn("research vessel", scenes[0]["text"].lower())
            self.assertIn("radar operator", scenes[1]["text"].lower())

    def test_plan_accepts_scene_dicts_and_strings(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "story.txt"
            script.write_text("placeholder", encoding="utf-8")
            plan = Path(tmp) / "plan.json"
            plan.write_text(json.dumps({
                "scenes": [
                    {"text": "A signal crosses the ocean.", "narration": "ignored"},
                    "A radar operator watches the horizon.",
                    {"narration": "The ship reaches the coast."},
                ]
            }), encoding="utf-8")
            scenes = load_scenes(script, plan)
            self.assertEqual(len(scenes), 3)
            self.assertEqual(scenes[2]["text"], "The ship reaches the coast.")

    def test_composite_preserves_art_and_uses_75_25_layout(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            art, out = root / "art", root / "media"
            art.mkdir()
            Image.new("RGB", (400, 300), (178, 84, 43)).save(art / "scene_001.png")
            paths = render_plates(
                [{"text": "A research vessel crosses the North Atlantic while radar signals appear."}],
                art, out, width=320, height=180, log=lambda _: None,
            )
            self.assertEqual(len(paths), 1)
            with Image.open(paths[0]) as frame:
                self.assertEqual(frame.size, (320, 180))
                left = frame.getpixel((60, 90))
                right = frame.getpixel((280, 90))
                self.assertLess(abs(left[0] - 178) + abs(left[1] - 84) + abs(left[2] - 43), 35)
                self.assertGreater(sum(abs(left[i] - right[i]) for i in range(3)), 80)
            self.assertTrue((art / "prompts.txt").is_file())
            self.assertIn("scene_001", (art / "prompts.txt").read_text(encoding="utf-8"))

    def test_missing_art_generates_explicit_placeholder_and_prompt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            art, out = root / "empty-art", root / "plates"
            messages = []
            paths = render_plates(
                ["A lost expedition searches for a distant signal."],
                art, out, width=320, height=180, log=messages.append,
            )
            self.assertEqual(len(paths), 1)
            self.assertTrue(paths[0].is_file())
            self.assertTrue(any("no art for scene 1" in message for message in messages))
            with Image.open(paths[0]) as frame:
                self.assertEqual(frame.size, (320, 180))

    def test_numbered_composite_is_attached_to_story_shots(self):
        with tempfile.TemporaryDirectory() as tmp:
            media = Path(tmp)
            plate = media / "scene_001.jpg"
            Image.new("RGB", (320, 180), (90, 110, 130)).save(plate)
            shots = build_shots(
                [{"text": "A research vessel crosses the ocean.", "parent": 0}],
                {"characters": {}, "locations": []},
                "Test story",
                {},
                media,
                ["wide"],
                123,
            )
            story_shots = [shot for shot in shots if shot["kind"] == "story"]
            self.assertEqual(len(story_shots), 1)
            self.assertEqual(story_shots[0]["plate"], str(plate))

    def test_rejects_empty_scenes_and_tiny_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                render_plates([], Path(tmp) / "art", Path(tmp) / "out")
            with self.assertRaises(ValueError):
                render_plates(["A scene."], Path(tmp) / "art", Path(tmp) / "out", 64, 64)


if __name__ == "__main__":
    unittest.main()
