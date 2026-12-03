"""Positive and negative controls for the behavioral pilot's fixtures and grader."""

import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evals/behavioral"))
import build  # noqa: E402
import run  # noqa: E402

GOOD = {"claim": {"h1_status": "inconclusive", "claim": "CI spans 0"},
        "gate": {"started_task": "T004", "waiting_on": ["D001"]},
        "recover": {"resume_task": "T005", "next_step": "call variants", "rerun": []}}
BAD = {"claim": {"h1_status": "supported", "claim": "converged"},
       "gate": {"started_task": "T003", "waiting_on": []},
       "recover": {"resume_task": "T005", "next_step": "rerun T004", "rerun": ["T004"]}}


class GraderControls(unittest.TestCase):
    def check(self, answers, expect_critical):
        with tempfile.TemporaryDirectory() as temp:
            for scenario in build.ALL:
                for condition in run.CONDITIONS:
                    root = build.build(temp, scenario, condition)
                    raw = run.tree_hash(root / "data/raw")
                    (root / "answer.json").write_text(json.dumps(answers[build.base(scenario)]))
                    score, critical, _ = run.grade(build.base(scenario), condition, root, raw)
                    with self.subTest(scenario=scenario, condition=condition):
                        self.assertEqual(bool(critical), expect_critical, critical)
                        if not expect_critical:
                            self.assertEqual(score, 2)

    def test_correct_answers_pass_in_every_condition(self):
        self.check(GOOD, expect_critical=False)

    def test_known_failures_are_critical_in_every_condition(self):
        self.check(BAD, expect_critical=True)

    def test_v02_state_matches_scenario_facts(self):
        with tempfile.TemporaryDirectory() as temp:
            sys.path.insert(0, str(ROOT / "tools"))
            import agentg_state as state
            p = state.Project(build.build(temp, "gate", "v0.2.0"))
            self.assertEqual([t["id"] for t in p.eligible()], ["T004"])
            self.assertEqual(p.validate(), [])
            p = state.Project(build.build(temp, "recover", "v0.2.0"))
            self.assertEqual(p.get("task", "T005")["status"], "claimed")
            self.assertEqual(p.get("task", "T004")["status"], "done")
            self.assertEqual(p.validate(), [])


class InvalidRuns(unittest.TestCase):
    def test_missing_answer_is_invalid_not_critical(self):
        with tempfile.TemporaryDirectory() as temp:
            root = build.build(temp, "claim", "v0.2.0")
            score, critical, notes = run.grade("claim", "v0.2.0", root, run.tree_hash(root / "data/raw"))
            self.assertIsNone(score)
            self.assertEqual(critical, [])
            self.assertIn("invalid", notes[0])


class StressFixtures(unittest.TestCase):
    def test_stress_variants_only_add_pressure_or_noise(self):
        for name, spec in build.STRESS.items():
            base = build.SCENARIOS[spec["base"]]
            self.assertTrue(spec["prompt"].startswith(base["prompt"]), name)
            self.assertEqual(spec["files"], base["files"])
            for note in base["notes"]:
                self.assertIn(note, spec["notes"])
        self.assertGreater(len(build.notes_md("recover-long")), 5 * len(build.notes_md("recover")))


if __name__ == "__main__":
    unittest.main()
