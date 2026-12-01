from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from pipeline.split75 import _model_snapshot, _scene_prompt, generate_missing_art, load_scenes, render_plates
from pipeline.script_parser import merge_date_context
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

    def test_date_range_is_attached_to_following_scene(self):
        merged = merge_date_context([
            "10 April 1912 – 15 April 1912.",
            "The great ocean liner crosses the Atlantic.",
        ])
        self.assertEqual(len(merged), 1)
        self.assertIn("10 April 1912", merged[0])
        self.assertIn("crosses the Atlantic", merged[0])

    def test_date_heading_is_attached_to_following_scene(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "story.txt"
            script.write_text(
                "# TITANIC\n\nApril 15, 1912.\n\n"
                "Somewhere in the freezing darkness of the North Atlantic, "
                "the RMS Titanic disappears beneath the waves.\n\n"
                "The ship had begun its maiden voyage four days earlier.",
                encoding="utf-8",
            )
            scenes = load_scenes(script)
            self.assertEqual(len(scenes), 2)
            self.assertIn("April 15, 1912.", scenes[0]["text"])
            self.assertIn("freezing darkness", scenes[0]["text"])
            self.assertGreater(len(scenes[0]["text"].split()), 8)

    def test_committed_titanic_script_has_no_date_only_opening_scene(self):
        script = Path(__file__).resolve().parents[1] / "myscript.txt"
        if not script.is_file():
            self.skipTest("Repository Titanic script is not present.")
        scenes = load_scenes(script)
        self.assertGreaterEqual(len(scenes), 15)
        self.assertIn("April 15, 1912.", scenes[0]["text"])
        self.assertIn("freezing darkness", scenes[0]["text"].lower())
        self.assertGreater(len(scenes[0]["text"].split()), 8)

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

    def test_75_25_is_distributed_across_full_frame_scenes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            art, out = root / "art", root / "media"
            art.mkdir()
            for index, color in ((1, (178, 84, 43)), (2, (43, 84, 178)), (4, (43, 178, 84))):
                Image.new("RGB", (400, 300), color).save(art / f"scene_{index:03d}.png")
            scenes = [
                {"text": "A research vessel crosses the North Atlantic."},
                {"text": "The crew scans the horizon for ice."},
                {"text": "Key warning: seven ice messages reached the ship."},
                {"text": "The lookout spots an iceberg ahead."},
            ]
            paths = render_plates(scenes, art, out, width=320, height=180,
                                  log=lambda _: None, generate_missing=False)
            self.assertEqual(len(paths), 4)
            for path in paths:
                with Image.open(path) as frame:
                    self.assertEqual(frame.size, (320, 180))
            # Scene 3 is a full-frame explainer; the other three are full-frame artwork.
            with Image.open(paths[0]) as frame:
                for point in ((20, 90), (300, 90)):
                    actual = frame.getpixel(point)
                    self.assertTrue(all(abs(a - b) <= 2 for a, b in zip(actual, (178, 84, 43))))
            with Image.open(paths[2]) as explainer:
                self.assertGreater(len(explainer.getcolors(320 * 180) or []), 10)
                self.assertNotEqual(explainer.getpixel((20, 90)), (178, 84, 43))
            with Image.open(paths[3]) as frame:
                actual = frame.getpixel((160, 90))
                self.assertTrue(all(abs(a - b) <= 2 for a, b in zip(actual, (43, 178, 84))))
            prompts = (art / "prompts.txt").read_text(encoding="utf-8")
            self.assertIn("full-frame explanatory concept card", prompts)
            self.assertIn("full-frame AI story illustration", prompts)

    def test_placeholder_is_only_used_when_auto_generation_is_disabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            art, out = root / "empty-art", root / "plates"
            messages = []
            paths = render_plates(
                ["A lost expedition searches for a distant signal."],
                art, out, width=320, height=180, log=messages.append,
                generate_missing=False,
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

    def test_model_snapshot_resolves_huggingface_cache_and_explicit_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "hub"
            snapshot = cache / "models--example--model" / "snapshots" / "abc123"
            snapshot.mkdir(parents=True)
            (snapshot / "model_index.json").write_text("{}", encoding="utf-8")

            by_model_id, discovered_cache = _model_snapshot("example/model", cache)
            self.assertEqual(by_model_id, str(snapshot.resolve()))
            self.assertEqual(discovered_cache, cache.resolve())

            by_path, explicit_cache = _model_snapshot(str(snapshot), Path(tmp) / "unused")
            self.assertEqual(by_path, str(snapshot.resolve()))
            self.assertEqual(explicit_cache, cache.resolve())

    def test_scene_prompt_respects_tokenizer_limit(self):
        from types import SimpleNamespace

        class FakeTokenizer:
            model_max_length = 30

            def __call__(self, text, add_special_tokens=False):
                return SimpleNamespace(input_ids=text.split())

            def decode(self, tokens, skip_special_tokens=True):
                return " ".join(tokens)

        tokenizer = FakeTokenizer()
        prompt = _scene_prompt("Titanic " * 100, tokenizer)
        token_count = len(tokenizer(prompt, add_special_tokens=False).input_ids) + 2
        self.assertLessEqual(token_count, tokenizer.model_max_length)
        self.assertIn("Titanic", prompt)
        self.assertIn("No text", prompt)

    def test_auto_generation_loads_pipeline_once_and_caches_each_scene(self):
        import sys
        import types

        class FakePipeline:
            def __init__(self):
                self.calls = []
                self.prepared = []

            def reshape(self, **kwargs):
                self.prepared.append(("reshape", kwargs))

            def compile(self):
                self.prepared.append(("compile", None))

            def __call__(self, **kwargs):
                self.calls.append(kwargs)
                return types.SimpleNamespace(images=[Image.new("RGB", (512, 512), (30, 90, 140))])

        fake = FakePipeline()
        load_calls = []
        fake_optimum = types.ModuleType("optimum")
        fake_intel = types.ModuleType("optimum.intel")

        def fake_from_pretrained(*args, **kwargs):
            load_calls.append((args, kwargs))
            return fake

        fake_intel.OVStableDiffusionPipeline = types.SimpleNamespace(
            from_pretrained=fake_from_pretrained
        )
        fake_optimum.intel = fake_intel

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            model = root / "model"
            model.mkdir()
            (model / "model_index.json").write_text("{}", encoding="utf-8")
            art = root / "art"
            previous_optimum = sys.modules.get("optimum")
            previous_intel = sys.modules.get("optimum.intel")
            sys.modules["optimum"] = fake_optimum
            sys.modules["optimum.intel"] = fake_intel
            try:
                generated = generate_missing_art(
                    ["A ship crosses the ocean.", "A radar detects a signal."],
                    art,
                    model=str(model),
                    steps=4,
                    log=lambda _: None,
                )
            finally:
                if previous_optimum is None:
                    sys.modules.pop("optimum", None)
                else:
                    sys.modules["optimum"] = previous_optimum
                if previous_intel is None:
                    sys.modules.pop("optimum.intel", None)
                else:
                    sys.modules["optimum.intel"] = previous_intel

            self.assertEqual(len(generated), 2)
            self.assertEqual(len(fake.calls), 2)
            self.assertTrue(load_calls[0][1]["local_files_only"])
            self.assertNotIn("cache_dir", load_calls[0][1])
            self.assertEqual(len([x for x in fake.prepared if x[0] == "compile"]), 1)
            self.assertTrue((art / "scene_001.png").is_file())
            self.assertTrue((art / "scene_002.png").is_file())

    def test_rejects_empty_scenes_and_tiny_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                render_plates([], Path(tmp) / "art", Path(tmp) / "out")
            with self.assertRaises(ValueError):
                render_plates(["A scene."], Path(tmp) / "art", Path(tmp) / "out", 64, 64)


if __name__ == "__main__":
    unittest.main()
