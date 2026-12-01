import inspect
import json
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline import director, orchestrator, spec_engine, story, variety  # noqa: E402

ENGINE = [
    {"text": "In 1886, Karl Benz built the first practical car in Mannheim, Germany."},
    {"text": "His wife, Bertha Benz, decided to prove it worked. She took her two sons and drove it to Pforzheim."},
    {"text": "Karl Benz was an inventor who feared the town would laugh. He waited at home."},
    {"text": "Later, Bertha Benz bought fuel from a pharmacist in Wiesloch. She smiled."},
]
COCAINE = [
    {"text": "Around 10,000 years ago, a forager climbed the high Andes mountains of Peru."},
    {"text": "He found a small green shrub and chewed a leaf, and his tiredness faded."},
    {"text": "In 1860, doctors praised the powder, but many patients became addicted and sick."},
]


NAMES = [{"name": "Karl Benz"}, {"name": "Bertha Benz"}]  # plan.json "characters", as the repo supports


def make(scenes, pid, registry=None, title="T", chars=None):
    sc, bible = story.analyze(scenes, chars if chars is not None else (NAMES if scenes is ENGINE else None))
    return sc, bible, spec_engine.build_spec(title, sc, bible, pid, registry)


class SpecEngineTests(unittest.TestCase):
    def test_era_region_and_cast_match_story_bible(self):
        sc, bible, doc = make(ENGINE, "p1")
        self.assertEqual(doc["era"], "industrial")
        self.assertEqual(doc["region"], "german")
        self.assertEqual(set(doc["cast"]), set(bible["characters"]))
        self.assertEqual(set(doc["cast"]), {"Karl Benz", "Bertha Benz"})

    def test_gender_from_pronouns_and_role_binding(self):
        _, _, doc = make(ENGINE, "p1")
        bertha = doc["cast"]["Bertha Benz"]
        self.assertEqual((bertha["gender"], bertha["gender_source"]), ("f", "name"))
        self.assertEqual(bertha["render"]["beard"], 0)
        karl = doc["cast"]["Karl Benz"]
        self.assertEqual((karl["gender"], karl["gender_source"], karl["role"]), ("m", "name", "inventor"))
        self.assertIsNone(bertha["role"])  # "from a pharmacist" in her sentence must not become her role

    def test_gender_falls_back_role_then_title_then_first_name_then_random(self):
        scenes = [{"text": "Queen Victoria walked to the palace."}, {"text": "Mrs. Hudson opened the door."},
                  {"text": "Karl Benz waited outside."}, {"text": "Zorblax stood nearby."}]
        names = [{"name": "Victoria"}, {"name": "Hudson"}, {"name": "Karl Benz"}, {"name": "Zorblax"}]
        sc, bible = story.analyze(scenes, names)
        cast = spec_engine.build_spec("T", sc, bible, "g1")["cast"]
        got = {n: (c["gender"], c["gender_source"]) for n, c in cast.items()}
        self.assertEqual(got["Victoria"], ("f", "role"))
        self.assertEqual(cast["Victoria"]["role"], "queen")
        self.assertEqual(got["Hudson"], ("f", "name"))      # honorific "Mrs."
        self.assertEqual(got["Karl Benz"], ("m", "name"))   # first-name lexicon
        self.assertEqual(got["Zorblax"][1], "random")

    def test_explicit_years_beat_stray_keywords_and_region_is_by_frequency(self):
        scenes = [{"text": "On April 10, 1912, the liner left Southampton in England."},
                  {"text": "She passed a Greek steamer."}, {"text": "A German vessel signalled."},
                  {"text": "The British crew waved."}, {"text": "Another British ship followed."}]
        sc, bible = story.analyze(scenes, [{"name": "Edward Smith"}])
        doc = spec_engine.build_spec("T", sc, bible, "r1")
        self.assertEqual(doc["era"], "industrial")           # "Greek" must not flip it to ancient
        self.assertEqual(doc["region"], "british")           # 3 british scenes beat one greek / one german
        self.assertEqual(doc["cast"]["Edward Smith"]["era"], "industrial")

    def test_short_name_shares_the_look_of_the_full_name(self):
        scenes = [{"text": "Captain Edward Smith ordered the engines astern in 1912."}, {"text": "Smith waited. He watched the sea."}]
        sc, bible = story.analyze(scenes, [{"name": "Edward Smith"}, {"name": "Smith"}])
        with tempfile.TemporaryDirectory() as d:
            reg = Path(d) / "r.json"
            doc = spec_engine.build_spec("T", sc, bible, "a1", reg)
            self.assertEqual(len(json.loads(reg.read_text())["productions"]["a1"]["cast"]), 1)  # one fingerprint
        self.assertEqual(doc["cast"]["Smith"]["render"], doc["cast"]["Edward Smith"]["render"])
        self.assertEqual(doc["cast"]["Smith"]["alias_of"], "Edward Smith")
        self.assertTrue(doc["cast"]["Smith"]["block"].startswith("Smith:"))
        self.assertEqual(doc["cast"]["Edward Smith"]["role"], "captain")
        self.assertEqual(doc["cast"]["Edward Smith"]["gender"], "m")
        self.assertEqual(list(doc["cast"]), ["Edward Smith", "Smith"])

    def test_pronouns_decide_unknown_names_but_ships_do_not_change_a_known_name(self):
        scenes = [{"text": "Zorblax climbed the hill. She was tired."}, {"text": "Captain Edward Smith ordered full astern. "
                  "The ship obeyed. She was the largest ship. Her engines roared. She shuddered."}]
        sc, bible = story.analyze(scenes, [{"name": "Zorblax"}, {"name": "Edward Smith"}])
        cast = spec_engine.build_spec("T", sc, bible, "s1")["cast"]
        self.assertEqual((cast["Zorblax"]["gender"], cast["Zorblax"]["gender_source"]), ("f", "pronouns"))
        self.assertEqual(cast["Edward Smith"]["gender"], "m")  # first name outranks "she" aimed at the ship

    def test_first_name_before_a_lone_surname_is_used(self):
        sc, bible = story.analyze([{"text": "Its wireless operator, Cyril Evans, sent a warning."}], [{"name": "Evans"}])
        c = spec_engine.build_spec("T", sc, bible, "f1")["cast"]["Evans"]
        self.assertEqual((c["gender"], c["gender_source"]), ("m", "name"))

    def test_unnamed_protagonist_takes_first_role_and_prehistoric_era(self):
        _, bible, doc = make(COCAINE, "p2")
        self.assertEqual(list(doc["cast"]), ["Protagonist"])
        c = doc["cast"]["Protagonist"]
        self.assertEqual(c["role"], "forager")
        self.assertEqual(c["gender"], "m")
        self.assertEqual(c["era"], "prehistoric")
        self.assertEqual(doc["region"], "andean")
        self.assertEqual(doc["mood"], "dark")

    def test_render_fields_are_valid_for_the_stage(self):
        _, _, doc = make(ENGINE, "p1")
        for c in doc["cast"].values():
            r = c["render"]
            for k in ("skin", "hair", "coat", "accent", "hatColor"):
                self.assertRegex(r[k], r"^#[0-9a-f]{6}$")
            self.assertIn(r["hairStyle"], (0, 1, 2, 3))
            self.assertIn(r["hat"], range(6))
            self.assertIn(r["beard"], (0, 1))
            self.assertIn(r["robe"], (0, 1))
            self.assertTrue(.85 <= r["height"] <= 1.1 and .85 <= r["build"] <= 1.15)
            self.assertTrue(c["block"].startswith(next(n for n, v in doc["cast"].items() if v is c)))
        json.dumps(doc)  # serialisable

    def test_deterministic_for_same_production(self):
        a = make(ENGINE, "same")[2]
        b = make(ENGINE, "same")[2]
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))
        self.assertNotEqual(json.dumps(a["cast"], sort_keys=True), json.dumps(make(ENGINE, "other")[2]["cast"], sort_keys=True))

    def test_registry_keeps_scripts_distinct_and_reruns_idempotent(self):
        with tempfile.TemporaryDirectory() as d:
            reg = Path(d) / "sub" / "reg.json"
            seen = set()
            for i in range(25):  # same cast shape every time: only the registry can keep them apart
                doc = make(ENGINE, f"prod{i}", reg)[2]
                for c in doc["cast"].values():
                    r = c["render"]
                    key = (r["coat"], r["hair"], r["hairStyle"])
                    self.assertNotIn(key, seen)
                    seen.add(key)
            make(ENGINE, "prod3", reg)  # re-running an earlier production replaces its own slot
            prods = json.loads(reg.read_text())["productions"]
            self.assertEqual(len(prods), 25)
            mine = {fp["k1"] for fp in prods["prod3"]["cast"]}
            others = {fp["k1"] for k, v in prods.items() if k != "prod3" for fp in v["cast"]}
            self.assertFalse(mine & others)

    def test_registry_is_capped_and_corrupt_file_reports_clearly(self):
        with tempfile.TemporaryDirectory() as d:
            reg = Path(d) / "reg.json"
            for i in range(spec_engine.REGISTRY_LIMIT + 5):
                make(COCAINE, f"x{i}", reg)
            prods = json.loads(reg.read_text())["productions"]
            self.assertEqual(len(prods), spec_engine.REGISTRY_LIMIT)
            self.assertNotIn("x0", prods)
            reg.write_text("{not json", encoding="utf-8")
            with self.assertRaises(spec_engine.SpecError):
                make(COCAINE, "y", reg)

    def test_empty_script_and_missing_tables_raise(self):
        with self.assertRaises(spec_engine.SpecError):
            spec_engine.build_spec("t", [{"text": "  "}], {"characters": {}}, "p")
        with self.assertRaises(spec_engine.SpecError):
            spec_engine.load_tables(Path(tempfile.gettempdir()) / "definitely_missing_tables.json")

    def test_attach_adds_cast_style_without_mutating_input(self):
        sc, bible, doc = make(ENGINE, "p1")
        segs = director.segment(sc)
        arch = variety.assign_archetypes([s["text"] for s in segs], random.Random(1))
        shots = director.build_shots(segs, bible, "T", {}, None, arch, 7)
        snapshot = json.dumps(shots, sort_keys=True, default=str)
        out = spec_engine.attach(shots, doc)
        self.assertEqual(json.dumps(shots, sort_keys=True, default=str), snapshot)
        self.assertEqual(len(out), len(shots))
        styled = [s for s in out if "cast_style" in s]
        self.assertTrue(styled)
        for before, after in zip(shots, out):
            self.assertTrue(before.items() <= {k: v for k, v in after.items() if k != "cast_style"}.items())
        for s in styled:
            self.assertTrue(set(s["cast_style"]) <= set(doc["cast"]))

    def test_markdown_lists_every_cast_member(self):
        _, _, doc = make(ENGINE, "p1")
        md = spec_engine.render_markdown(doc)
        for n in doc["cast"]:
            self.assertIn(f"### {n}", md)

    def test_orchestrator_exposes_opt_in_flag_default_off(self):
        p = inspect.signature(orchestrator.run).parameters
        self.assertIs(p["spec"].default, False)
        self.assertIsNone(p["spec_registry"].default)

    def test_cli_preview_writes_files(self):
        with tempfile.TemporaryDirectory() as d:
            script = Path(d) / "s.txt"
            script.write_text(" ".join(x["text"] for x in ENGINE), encoding="utf-8")
            rc = spec_engine.main([str(script), "--out", str(Path(d) / "o"), "--no-register"])
            self.assertEqual(rc, 0)
            doc = json.loads((Path(d) / "o" / "spec.json").read_text(encoding="utf-8"))
            self.assertTrue(doc["cast"])
            self.assertTrue((Path(d) / "o" / "master_spec.md").is_file())
            self.assertEqual(spec_engine.main([str(Path(d) / "missing.txt")]), 2)

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_stage_js_is_valid_and_keeps_default_character_path(self):
        stage = ROOT / "web_renderer" / "stage.js"
        self.assertEqual(subprocess.run(["node", "--check", str(stage)]).returncode, 0)
        src = stage.read_text(encoding="utf-8")
        self.assertIn("function character(name,productionId)", src)  # original function untouched
        self.assertIn('Object.assign(character(name||"Protagonist",production),s.cast_style&&', src)

    def test_pacing_is_one_short_idea_per_shot_and_ends_with_timeline_and_outro(self):
        sc, bible, doc = make(ENGINE, "p1")
        segs = director.segment(sc)
        self.assertTrue(all(len(s["text"].split()) <= 9 for s in segs))
        arch = variety.assign_archetypes([s["text"] for s in segs], random.Random(1))
        shots = director.build_shots(segs, bible, "T", {}, None, arch, 7)
        self.assertEqual([s["kind"] for s in (shots[0], shots[-2], shots[-1])], ["hook", "timeline", "outro"])
        body = [s for s in shots if s["kind"] == "story"]
        self.assertTrue(all(1.5 <= s["duration"] <= 2.8 for s in body))
        self.assertEqual(len(director.retime(shots, {0: 3.0}, 30)), len(shots))

    def test_prompts_follow_master_template(self):
        from pipeline import prompts
        sc, bible, doc = make(ENGINE, "p1")
        segs = director.segment(sc)
        arch = variety.assign_archetypes([s["text"] for s in segs], random.Random(1))
        shots = spec_engine.attach(director.build_shots(segs, bible, "T", {}, None, arch, 7), doc)
        pr = prompts.build(doc, shots)
        self.assertEqual(len(pr["shots"]), len(shots))
        self.assertTrue(all(p["prompt"].endswith("no text, no logos, no watermark.") for p in pr["shots"]))
        self.assertEqual({r["name"] for r in pr["references"]}, set(doc["cast"]))
        self.assertIn("photorealistic", pr["shots"][0]["negative"])


if __name__ == "__main__":
    unittest.main()
