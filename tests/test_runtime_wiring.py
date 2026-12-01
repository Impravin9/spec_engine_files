"""Smoke tests for the standalone Spec Engine runtime wiring."""
from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class RuntimeWiringTests(unittest.TestCase):
    def test_cinema_help_loads_without_external_project(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "cinema.py"), "--help"],
            cwd=ROOT, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--spec", result.stdout)
        self.assertIn("--renderer", result.stdout)

    def test_cinematic_pipeline_modules_import(self):
        from pipeline import orchestrator
        from pipeline.browser_renderer import render_video
        from pipeline import spec_engine

        self.assertTrue(callable(orchestrator.run))
        self.assertTrue(callable(render_video))
        self.assertTrue(callable(spec_engine.build_spec))


if __name__ == "__main__":
    unittest.main()
