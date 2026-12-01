import unittest

from pipeline.scene_adaptation import adapt_scenes


class SceneAdaptationTests(unittest.TestCase):
    def test_dialogue_beats_receive_different_visual_treatments(self):
        scenes = [
            {"text": "The workers built a new factory beside the river."},
            {"text": "Production increased by 45 percent in three years."},
            {"text": "Unlike the factory, nearby homes had no clean water."},
            {"text": "A government report revealed the missing investment."},
            {"text": "The shortage happened because the old pipeline was failing."},
        ]
        enriched, archetypes = adapt_scenes(scenes)
        self.assertEqual(len(enriched), len(scenes))
        self.assertEqual(len(archetypes), len(scenes))
        self.assertEqual(archetypes[1], "animated_chart")
        self.assertEqual(archetypes[2], "split_comparison")
        self.assertEqual(archetypes[3], "document_zoom")
        self.assertEqual(archetypes[4], "concept_flow")
        self.assertTrue(all(item.get("visual_intent") for item in enriched))
        self.assertTrue(all(item.get("visual_reason") for item in enriched))

    def test_repeated_evidence_language_does_not_lock_all_scenes(self):
        scenes = [
            {"text": "The official report described the crisis."},
            {"text": "The report included testimony from local families."},
            {"text": "The archive contained another report about the same event."},
        ]
        _, archetypes = adapt_scenes(scenes)
        self.assertGreater(len(set(archetypes)), 1)

    def test_source_text_is_never_rewritten(self):
        scenes = [{"text": "A child carried water across the village."}]
        enriched, _ = adapt_scenes(scenes)
        self.assertEqual(enriched[0]["text"], scenes[0]["text"])
        self.assertNotIn("visual_intent", scenes[0])


if __name__ == "__main__":
    unittest.main()
