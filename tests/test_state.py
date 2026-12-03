"""Deterministic tests of project state, scientific rules, packets and dashboard."""

import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import agentg_dashboard as dashboard  # noqa: E402
import agentg_state as state  # noqa: E402

HYPOTHESIS = dict(kind="hypothesis", title="GC bias", question="Does depth vary with GC?",
                  hypotheses="H1: depth falls at high GC => negative slope",
                  alternatives="mappability confound", controls="shuffled null",
                  acceptance="CI excludes 0")


class StateTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="agentg-state-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        state.init_state(self.root, "demo", apply=True)
        self.p = state.Project(self.root)

    def reload(self):
        self.p = state.Project(self.root)
        return self.p

    def chain(self):
        self.p.add("spec", dict(HYPOTHESIS))
        self.p.add("task", dict(title="simulate", spec="S001", paths="outputs/T001"))
        self.p.add("task", dict(title="fit", spec="S001", depends_on="T001",
                                paths="outputs/T002", tests_hypothesis="H1"))

    # -- specifications -------------------------------------------------------
    def test_spec_kinds_require_appropriate_structure(self):
        with self.assertRaisesRegex(state.StateError, "requires alternatives"):
            self.p.add("spec", {k: v for k, v in HYPOTHESIS.items() if k != "alternatives"})
        with self.assertRaisesRegex(state.StateError, "stopping_rule"):
            self.p.add("spec", dict(kind="exploratory", title="look", question="what?"))
        with self.assertRaisesRegex(state.StateError, "acceptance"):
            self.p.add("spec", dict(kind="engineering", title="refactor"))
        # Engineering and exploratory work need no hypothesis structure.
        self.p.add("spec", dict(kind="engineering", title="refactor", acceptance="tests pass"))
        self.p.add("spec", dict(kind="exploratory", title="look", question="what?",
                                stopping_rule="two days or three plots"))

    def test_add_cannot_bypass_commands_or_escape_state(self):
        for kind, fields in (("task", dict(title="x", status="done")),
                             ("task", dict(title="x", owner="me")),
                             ("spec", dict(HYPOTHESIS, frozen="2020-01-01")),
                             ("decision", dict(question="q", status="decided")),
                             ("evidence", dict(level="analysis", summary="s", after_freeze="true"))):
            with self.assertRaisesRegex(state.StateError, "through commands"):
                self.p.add(kind, fields)
        with self.assertRaisesRegex(state.StateError, "id must be"):
            self.p.add("task", dict(title="x", id="../../escape"))
        self.assertFalse((self.root / "escape.json").exists())
        self.assertEqual(self.p.records["task"], {})

    def test_hypothesis_requires_prediction(self):
        with self.assertRaisesRegex(state.StateError, "prediction"):
            self.p.add("spec", dict(HYPOTHESIS, hypotheses="H1: something vague"))

    # -- dependencies, gates, ownership ----------------------------------------
    def test_dependencies_and_decisions_gate_eligibility(self):
        self.chain()
        self.p.freeze("S001")
        self.p.add("decision", dict(question="Use real data?", options="yes,no", blocks="T002"))
        self.assertEqual([t["id"] for t in self.p.eligible()], ["T001"])
        with self.assertRaisesRegex(state.StateError, "waits for T001.*decision D001"):
            self.p.transition("T002", "claimed", owner="b")
        self.p.transition("T001", "claimed", owner="a")
        self.p.add("evidence", dict(task="T001", level="execution", summary="ran"))
        self.p.transition("T001", "done")
        self.assertEqual(self.p.eligible(), [])
        with self.assertRaisesRegex(state.StateError, "one of"):
            self.p.decide("D001", "maybe", "Nick")
        self.p.decide("D001", "yes", "Nick")
        self.assertEqual([t["id"] for t in self.p.eligible()], ["T002"])

    def test_unfrozen_spec_blocks_hypothesis_test(self):
        self.chain()
        self.p.add("task", dict(title="pilot", spec="S001", tests_hypothesis="H1"))
        self.assertIn("criteria not frozen", "; ".join(self.p.eligibility(self.p.get("task", "T003"))))

    def test_invalid_transitions_refused(self):
        self.chain()
        with self.assertRaisesRegex(state.StateError, "todo -> done"):
            self.p.transition("T001", "done")
        with self.assertRaisesRegex(state.StateError, "owner"):
            self.p.transition("T001", "claimed")
        self.p.transition("T001", "claimed", owner="a")
        with self.assertRaisesRegex(state.StateError, "evidence"):
            self.p.transition("T001", "done")
        with self.assertRaisesRegex(state.StateError, "reason"):
            self.p.transition("T001", "blocked")

    def test_overlapping_write_paths_cannot_be_claimed_in_parallel(self):
        self.p.add("task", dict(title="a", paths="results/shared"))
        self.p.add("task", dict(title="b", paths="results/shared/sub"))
        self.p.add("task", dict(title="c", paths="results/other"))
        self.p.transition("T001", "claimed", owner="agent-1")
        with self.assertRaisesRegex(state.StateError, "overlap T001"):
            self.p.transition("T002", "claimed", owner="agent-2")
        self.p.transition("T003", "claimed", owner="agent-2")  # independent work proceeds

    def test_cycles_and_dangling_references_detected(self):
        with self.assertRaisesRegex(state.StateError, "unknown task T009"):
            self.p.add("task", dict(title="x", depends_on="T009"))
        self.p.add("task", dict(title="a"))
        self.p.add("task", dict(title="b", depends_on="T001"))
        task = self.p.get("task", "T001")
        task["depends_on"] = ["T002"]
        self.p.save("task", task, "manual-edit")
        self.assertTrue(any("cycle" in p for p in self.reload().validate()))

    def test_hand_edited_premature_progress_detected(self):
        self.chain()
        task = self.p.get("task", "T002")
        task.update(status="done")
        self.p.save("task", task, "manual-edit")
        problems = " ".join(self.reload().validate())
        self.assertIn("before dependency T001", problems)
        self.assertIn("done without evidence", problems)

    # -- evidence and claims ----------------------------------------------------
    def test_execution_cannot_support_hypothesis(self):
        self.chain()
        with self.assertRaisesRegex(state.StateError, "not scientific support"):
            self.p.add("evidence", dict(task="T002", spec="S001", hypothesis="H1",
                                        level="execution", outcome="supports", summary="exit 0"))
        with self.assertRaisesRegex(state.StateError, "not scientific support"):
            self.p.add("evidence", dict(task="T002", spec="S001", hypothesis="H1",
                                        level="regression", outcome="refutes", summary="snapshot"))

    def test_conclusion_requires_frozen_criteria_and_qualifying_evidence(self):
        self.chain()
        early = self.p.add("evidence", dict(task="T002", spec="S001", hypothesis="H1",
                                            level="analysis", outcome="supports", summary="peek"))
        with self.assertRaisesRegex(state.StateError, "freeze"):
            self.p.conclude("S001", "H1", "supported", [early["id"]])
        self.p.freeze("S001")
        with self.assertRaisesRegex(state.StateError, "after freezing"):
            self.p.conclude("S001", "H1", "supported", [early["id"]])
        late = self.p.add("evidence", dict(task="T002", spec="S001", hypothesis="H1",
                                           level="analysis", outcome="inconclusive", summary="CI spans 0"))
        with self.assertRaisesRegex(state.StateError, "use 'inconclusive'"):
            self.p.conclude("S001", "H1", "supported", [late["id"]])
        spec = self.p.conclude("S001", "H1", "inconclusive", [late["id"]])
        self.assertEqual(spec["hypotheses"][0]["status"], "inconclusive")

    def test_negative_result_is_a_legitimate_conclusion(self):
        self.chain()
        self.p.freeze("S001")
        e = self.p.add("evidence", dict(spec="S001", hypothesis="H1", level="independent",
                                        outcome="refutes", summary="slope +0.1 [0.05, 0.2]"))
        self.p.conclude("S001", "H1", "refuted", [e["id"]])
        self.assertEqual(self.reload().validate(), [])

    def test_hand_edited_unsupported_claim_detected(self):
        self.chain()
        e = self.p.add("evidence", dict(task="T001", level="execution", summary="ran"))
        spec = self.p.get("spec", "S001")
        spec["hypotheses"][0].update(status="supported", evidence=[e["id"]])
        self.p.save("spec", spec, "manual-edit")
        self.assertTrue(any("without qualifying" in p for p in self.reload().validate()))

    def test_artifact_hash_drift_detected(self):
        artifact = self.root / "result.tsv"
        artifact.write_text("a\t1\n")
        self.p.add("evidence", dict(level="execution", summary="table", artifacts="result.tsv"))
        self.assertEqual(self.reload().validate(), [])
        artifact.write_text("a\t2\n")
        self.assertTrue(any("changed since recorded" in p for p in self.reload().validate()))

    def test_superseding_evidence_keeps_history(self):
        artifact = self.root / "result.tsv"
        artifact.write_text("v1\n")
        first = self.p.add("evidence", dict(level="execution", summary="v1", artifacts="result.tsv"))
        artifact.write_text("v2\n")
        self.assertTrue(self.reload().validate())
        self.p.add("evidence", dict(level="execution", summary="v2", artifacts="result.tsv",
                                    supersedes=first["id"]))
        fresh = self.reload()
        self.assertEqual(fresh.validate(), [])
        self.assertEqual(fresh.get("evidence", first["id"])["summary"], "v1")
        self.assertEqual(fresh.get("evidence", first["id"])["superseded_by"], "E002")

    # -- recovery -----------------------------------------------------------------
    def test_state_survives_restart_and_log_records_history(self):
        self.chain()
        self.p.transition("T001", "claimed", owner="model-a")
        task = self.p.get("task", "T001")
        task["handoff"] = "halfway; rerun step 2"
        self.p.save("task", task, "handoff")
        fresh = self.reload()  # a different model or session after compaction
        self.assertEqual(fresh.get("task", "T001")["owner"], "model-a")
        self.assertIn("halfway", state.build_packet(fresh, "T001")[0])
        events = [json.loads(l) for l in (self.root / ".agentg/state/log.jsonl").read_text().splitlines()]
        self.assertEqual([e["event"] for e in events][-2:], ["status:claimed", "handoff"])
        self.assertFalse(list(self.root.rglob("*.tmp")))

    # -- context packets ---------------------------------------------------------
    def test_packet_respects_budget_and_lists_omissions(self):
        self.chain()
        task = self.p.get("task", "T002")
        task.update(role="validation-engineer", skills=["independent-validation"])
        self.p.save("task", task, "edit")
        full, stats = state.build_packet(self.p, "T002", budget=8000)
        self.assertEqual(stats["omitted"], {})
        small, stats = state.build_packet(self.p, "T002", budget=1300)
        self.assertLessEqual(stats["estimated_tokens"], 1300)
        self.assertIn("skill:independent-validation", stats["omitted"])
        self.assertIn("Omitted to fit budget", small)
        for essential in ("CI excludes 0", "Shared constitution", "Task packet T002"):
            self.assertIn(essential, small)

    def test_essential_context_never_silently_truncated(self):
        self.chain()
        meta = self.p.meta
        meta["constraints"] = ["Never modify raw/ " * 50]
        with self.assertRaisesRegex(state.StateError, "never truncated"):
            state.build_packet(self.p, "T001", budget=900)

    def test_decided_decisions_remain_binding_context(self):
        self.chain()
        self.p.add("decision", dict(question="min_qual for calling?", options="20,30", blocks="T002"))
        self.p.decide("D001", "30", "PI", "after QC review")
        text, _ = state.build_packet(self.p, "T002")
        self.assertIn("D001 DECIDED by PI: min_qual for calling? -> 30 (after QC review)", text)

    def test_packet_excludes_unrelated_and_archived_material(self):
        self.chain()
        self.p.add("spec", dict(kind="engineering", title="Old pipeline refactor",
                                acceptance="SECRET-OLD-CRITERION", status="closed"))
        self.p.add("task", dict(title="unrelated", spec="S002"))
        text, _ = state.build_packet(self.p, "T001")
        self.assertNotIn("SECRET-OLD-CRITERION", text)
        self.assertNotIn("unrelated", text)

    # -- lessons ------------------------------------------------------------------
    def test_lessons_private_by_default_and_not_exported(self):
        self.p.add("lesson", dict(kind="failure", scope="general", text="private finding"))
        self.p.add("lesson", dict(kind="success", scope="general", private="false",
                                  text="freeze criteria before fitting"))
        self.p.add("lesson", dict(kind="inefficiency", scope="project", private="false",
                                  text="local path quirk"))
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            subprocess_args = ["--root", str(self.root), "lessons", "--export"]
            sys.argv = ["agentg"] + subprocess_args
            import agentg
            self.assertEqual(agentg.main(), 0)
        self.assertIn("freeze criteria", out.getvalue())
        self.assertNotIn("private finding", out.getvalue())
        self.assertNotIn("local path quirk", out.getvalue())
        self.assertIn("1 general lesson(s) held back", err.getvalue())

    # -- dashboard ----------------------------------------------------------------
    def test_dashboard_derives_from_state_and_escapes_content(self):
        self.chain()
        self.p.add("decision", dict(question="<script>alert(1)</script> real data?", blocks="T002"))
        html = dashboard.render(self.p, self.p.validate())
        self.assertNotIn("<script>alert", html)
        self.assertIn("&lt;script&gt;", html)
        for section in ("Dependency flowchart", "Decisions requiring human input", "Hypotheses",
                        "Evidence quality", "Validation status", "T001", "○ todo"):
            self.assertIn(section, html)


class CliTests(unittest.TestCase):
    def test_cli_round_trip_without_network_or_vendor_files(self):
        with tempfile.TemporaryDirectory() as temp:
            run = lambda *a: subprocess.run([sys.executable, str(ROOT / "tools/agentg.py"),
                                             "--root", temp, *a], capture_output=True, text=True)
            self.assertEqual(run("init", temp, "--state-only").returncode, 0)
            self.assertFalse((Path(temp) / ".agentg").exists())  # preview writes nothing
            self.assertEqual(run("init", temp, "--state-only", "--apply").returncode, 0)
            self.assertEqual(run("add", "task", "title=hello").returncode, 0)
            self.assertIn("T001", run("next").stdout)
            failed = run("done", "T001")
            self.assertEqual(failed.returncode, 1)
            self.assertIn("cannot move todo -> done", failed.stderr)
            self.assertEqual(run("dashboard").returncode, 0)
            self.assertTrue((Path(temp) / ".agentg/build/dashboard.html").is_file())
            self.assertEqual(sorted(p.name for p in Path(temp).iterdir()), [".agentg"])

    def test_state_only_init_refuses_existing_state(self):
        with tempfile.TemporaryDirectory() as temp:
            state.init_state(temp, "x", apply=True)
            with self.assertRaisesRegex(state.StateError, "already exists"):
                state.init_state(temp, "x", apply=True)

    def test_worktree_isolates_claimed_task(self):
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp) / "repo"
            repo.mkdir()
            git = lambda *a: subprocess.run(["git", "-C", str(repo), *a], check=True,
                                            capture_output=True)
            git("init", "-q")
            git("-c", "user.email=t@example.invalid", "-c", "user.name=t", "commit", "-q",
                "--allow-empty", "-m", "init")
            state.init_state(repo, "r", apply=True)
            project = state.Project(repo)
            project.add("task", dict(title="w"))
            path = state.worktree(project, "T001")
            self.assertTrue((path / ".git").exists())
            self.assertEqual(path, Path(temp) / "repo-worktrees" / "T001")


if __name__ == "__main__":
    unittest.main()
