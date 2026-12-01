import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from pipeline.docu import DocuRenderer


class NeuralVisualTests(unittest.TestCase):
    def test_medium_story_shot_is_eligible_for_original_artwork(self):
        shot = {
            "id": 0, "kind": "story", "archetype": "medium", "visual_type": "aircraft",
            "text": "The aircraft banked sharply over the Atlantic.",
            "visual_direction": "A low-angle aircraft illustration above layered ocean clouds",
            "frame_start": 0, "frames": 30, "duration": 1.0,
        }
        renderer = DocuRenderer({"shots": [shot]}, 640, 360, 15, neural_images=True)
        with patch.object(renderer, "_generate", return_value=Image.new("RGB", (512, 512))) as generate:
            plate = renderer._plate(shot)
        self.assertIsNotNone(plate)
        generate.assert_called_once_with(shot)

    def test_non_story_cards_do_not_trigger_neural_artwork(self):
        shot = {"id": 1, "kind": "timeline", "archetype": "wide", "text": "Timeline",
                "frame_start": 0, "frames": 30}
        renderer = DocuRenderer({"shots": [shot]}, 640, 360, 15, neural_images=True)
        with patch.object(renderer, "_generate") as generate:
            self.assertIsNone(renderer._plate(shot))
        generate.assert_not_called()

    def test_prompt_contains_exact_narration_and_scene_direction(self):
        class FakePipeline:
            def __call__(self, prompt, **kwargs):
                self.prompt = prompt
                self.kwargs = kwargs
                class Result:
                    images = [Image.new("RGB", (512, 512))]
                return Result()

        with tempfile.TemporaryDirectory() as tmp:
            shot = {
                "id": 2, "kind": "story", "visual_type": "ship",
                "text": "The liner struck an iceberg in the North Atlantic.",
                "visual_direction": "A side profile of the liner at the iceberg impact",
            }
            renderer = DocuRenderer({"shots": [shot]}, 640, 360, 15, neural_images=True,
                                    neural_cache_dir=tmp)
            fake = FakePipeline()
            renderer._pipe = fake
            image = renderer._generate(shot)
            self.assertIsNotNone(image)
            self.assertIn(shot["text"], fake.prompt)
            self.assertIn(shot["visual_direction"], fake.prompt)
            self.assertIn("negative_prompt", fake.kwargs)
            self.assertEqual(len(list(Path(tmp).glob("*.png"))), 1)


if __name__ == "__main__":
    unittest.main()
