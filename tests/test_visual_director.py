import unittest

from pipeline import director
from pipeline.visual_director import enrich


class VisualDirectorTests(unittest.TestCase):
    def test_concrete_plant_action_gets_object_shot(self):
        shot = enrich([{"text": "The villagers harvested coca leaves on the Andean terraces."}])[0]
        self.assertIn("plant", shot["visual_objects"])
        self.assertEqual(shot["visual_action"], "harvest")
        self.assertEqual(shot["visual_archetype"], "object")
        self.assertEqual(shot["location"], "mountain")

    def test_apothecary_scene_uses_interior_setting(self):
        shot = enrich([{"text": "The chemist mixed the powder in an apothecary."}])[0]
        self.assertEqual(shot["location"], "interior")
        self.assertEqual(shot["visual_action"], "prepare")
        self.assertEqual(shot["action"], "discover")

    def test_mechanism_explanation_can_be_conceptual(self):
        shot = enrich([{"text": "This is how pressure causes the piston to move."}])[0]
        self.assertEqual(shot["visual_archetype"], "concept")
        self.assertIn("engine", shot["visual_objects"])

    def test_specific_beats_do_not_use_a_fixed_cycle(self):
        source = [
            {"text": "A farmer harvested the plant."},
            {"text": "The chemist mixed the powder in a laboratory."},
            {"text": "The medicine was tested."},
            {"text": "The discovery changed the city."},
        ]
        result = enrich(source)
        self.assertEqual(len(result), len(source))
        self.assertGreaterEqual(len({s["visual_archetype"] for s in result}), 2)
        self.assertTrue(all(s["visual_description"] for s in result))

    def test_visual_metadata_survives_shot_planning(self):
        segments = enrich([{
            "text": "The villagers harvested coca leaves on the Andean terraces.",
            "parent": 0,
            "characters": ["Protagonist"],
            "location": "mountain",
            "action": "discover",
            "emotion": "curiosity",
        }])
        archetypes = [s["visual_archetype"] for s in segments]
        shots = director.build_shots(
            segments, {"characters": {"Protagonist": {}}}, "Test", {},
            None, archetypes, 17
        )
        story_shot = next(s for s in shots if s["kind"] == "story")
        self.assertEqual(story_shot["archetype"], "object")
        self.assertIn("plant", story_shot["visual_objects"])
        self.assertEqual(story_shot["visual_action"], "harvest")
        self.assertEqual(story_shot["visual_location"], "mountain")


if __name__ == "__main__":
    unittest.main()
