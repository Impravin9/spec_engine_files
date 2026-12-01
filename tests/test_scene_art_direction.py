import unittest

from pipeline.art_direction import classify_visual, visual_direction
from pipeline.story import analyze
from pipeline.director import build_shots, retime


class SceneArtDirectionTests(unittest.TestCase):
    def test_object_scene_does_not_inherit_previous_character(self):
        scenes, bible = analyze([
            {"text": "Captain Amelia Earhart walked toward the aircraft."},
            {"text": "The aircraft crossed the ocean at night."},
        ])
        self.assertTrue(scenes[0]["characters"])
        self.assertEqual(scenes[1]["characters"], [])

    def test_pronoun_keeps_character_when_scene_is_person_led(self):
        scenes, _ = analyze([
            {"text": "Captain Amelia Earhart walked into the hangar."},
            {"text": "She looked at the damaged engine."},
        ])
        self.assertTrue(scenes[1]["characters"])

    def test_visual_subjects_are_specific(self):
        self.assertEqual(classify_visual("A satellite transmitted a signal"), "satellite")
        self.assertEqual(classify_visual("A handwritten letter revealed the truth"), "document")
        self.assertEqual(classify_visual("The aircraft climbed through clouds"), "aircraft")
        self.assertEqual(classify_visual("The forest recovered after the fire"), "nature")

    def test_character_instruction_is_absent_when_not_needed(self):
        direction = visual_direction("A satellite transmitted a signal", "satellite", "object", False)
        self.assertIn("no people", direction)

    def test_director_does_not_assign_a_default_protagonist(self):
        shots = build_shots(
            [{"text": "A satellite transmitted a signal", "parent": 0}],
            {"characters": {}, "locations": []}, "Test", {}, None, ["object"], 1,
        )
        self.assertEqual(shots[0]["characters"], [])
        self.assertEqual(shots[0]["subject"], "")
        self.assertEqual(shots[0]["visual_type"], "satellite")
        self.assertIn("no people", shots[0]["visual_direction"])

    def test_retime_splits_any_visual_over_four_seconds(self):
        shots = [{"id": 0, "seg": 0, "duration": 2.5, "frame_start": 0, "frames": 75}]
        result = retime(shots, {0: 9.2}, 30)
        self.assertEqual(len(result), 3)
        self.assertLessEqual(max(x["duration"] for x in result), 4.0)
        self.assertEqual(result[-1]["frame_start"] + result[-1]["frames"], 276)


if __name__ == "__main__":
    unittest.main()
