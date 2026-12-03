"""Audit tests: concurrency, worktree merges, staleness, amendments, protected decisions."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ProcessPoolExecutor

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import agentg_state as state  # noqa: E402

CLI = [sys.executable, str(ROOT / "tools/agentg.py")]
SPEC = ["kind=hypothesis", "title=GC", "question=q?", "hypotheses=H1: depth falls => negative slope",
        "alternatives=mappability", "controls=null", "acceptance=CI excludes 0"]


def cli(root, *args, env=None):
    return subprocess.run(CLI + ["--root", str(root), *args], capture_output=True, text=True,
                          env=dict(os.environ, **(env or {})))


def _claim(args):
    root, task, owner = args
    return cli(root, "claim", task, "--owner", owner).returncode


def _evidence(args):
    root, i = args
    return cli(root, "add", "evidence", f"summary=run {i}").returncode


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), "-c", "user.email=t@example.invalid",
                           "-c", "user.name=t", *args], check=True, capture_output=True, text=True)


class Concurrency(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        state.init_state(self.root, "c", apply=True)

    def test_parallel_claims_of_overlapping_paths_admit_exactly_one(self):
        for i in range(8):
            cli(self.root, "add", "task", f"title=t{i}", "paths=results/shared")
        jobs = [(self.root, f"T{i + 1:03d}", f"agent-{i}") for i in range(8)]
        with ProcessPoolExecutor(8) as pool:
            codes = list(pool.map(_claim, jobs))
        self.assertEqual(codes.count(0), 1, codes)
        claimed = [t for t in state.Project(self.root).records["task"].values() if t["status"] == "claimed"]
        self.assertEqual(len(claimed), 1)

    def test_parallel_writers_lose_nothing(self):
        with ProcessPoolExecutor(8) as pool:
            codes = list(pool.map(_evidence, [(self.root, i) for i in range(24)]))
        self.assertEqual(codes, [0] * 24)
        p = state.Project(self.root)
        self.assertEqual(len(p.records["evidence"]), 24)
        log = (self.root / ".agentg/state/log.jsonl").read_text().splitlines()
        self.assertEqual(len(log), 24)
        self.assertFalse(list((self.root / ".agentg/state").rglob("*.tmp")))
        self.assertFalse((self.root / ".agentg/state/.lock").exists())

    def test_stale_lock_from_crashed_process_is_recovered(self):
        lock = self.root / ".agentg/state/.lock"
        lock.write_text("99999 crashed\n")
        old = os.path.getmtime(lock) - state.STALE_LOCK_SECONDS - 5
        os.utime(lock, (old, old))
        self.assertEqual(cli(self.root, "add", "task", "title=x").returncode, 0)

    def test_live_lock_times_out_instead_of_corrupting(self):
        (self.root / ".agentg/state/.lock").write_text("busy\n")
        with self.assertRaisesRegex(state.StateError, "locked"):
            with state.locked(self.root, timeout=0.2):
                pass


class Worktrees(unittest.TestCase):
    def test_parallel_worktree_branches_merge_without_conflict(self):
        with tempfile.TemporaryDirectory() as temp:
            main = Path(temp) / "proj"
            main.mkdir()
            git(main, "init", "-q", "-b", "main")
            self.assertEqual(cli(main, "init", str(main), "--state-only", "--apply").returncode, 0)
            for title, paths in (("a", "outputs/a"), ("b", "outputs/b")):
                cli(main, "add", "task", f"title={title}", f"paths={paths}")
            git(main, "add", "-A")
            git(main, "commit", "-q", "-m", "seed")
            for task in ("T001", "T002"):
                result = cli(main, "claim", task, "--owner", f"agent-{task}", "--worktree")
                self.assertEqual(result.returncode, 0, result.stderr)
            for task in ("T001", "T002"):
                wt = Path(temp) / "proj-worktrees" / task
                (wt / f"outputs/{task}").mkdir(parents=True)
                (wt / f"outputs/{task}/r.txt").write_text(task)
                result = cli(wt, "done", task, "--evidence", f"made {task}",
                             "--artifacts", f"outputs/{task}/r.txt", env={"AGENTG_OWNER": f"agent-{task}"})
                self.assertEqual(result.returncode, 0, result.stderr)
                git(wt, "add", "-A")
                git(wt, "commit", "-q", "-m", f"finish {task}")
            for task in ("T001", "T002"):
                git(main, "merge", "-q", "--no-edit", f"agentg/{task}")
            p = state.Project(main)
            self.assertEqual({t["status"] for t in p.records["task"].values()}, {"done"})
            self.assertEqual(sorted(p.records["evidence"]), ["E001-T001", "E001-T002"])
            self.assertEqual(p.validate(), [])


class ScientificRules(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        state.init_state(self.root, "s", apply=True)

    def run_ok(self, *args, **kw):
        result = cli(self.root, *args, **kw)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def test_one_step_done_infers_hypothesis_and_defaults_to_weakest_level(self):
        self.run_ok("add", "spec", *SPEC)
        self.run_ok("freeze", "S001")
        self.run_ok("add", "task", "title=fit", "spec=S001", "tests_hypothesis=H1")
        self.run_ok("claim", "T001")
        self.run_ok("claim", "T001")  # idempotent for the same owner
        self.assertIn("claimed by agent", cli(self.root, "claim", "T001", "--owner", "other").stderr)
        result = cli(self.root, "done", "T001", "--evidence", "ran", "--outcome", "supports")
        self.assertIn("not scientific support", result.stderr)  # execution by default
        self.run_ok("done", "T001", "--evidence", "slope -0.2 [-0.3,-0.1]", "--level", "analysis",
                    "--outcome", "supports")
        e = state.Project(self.root).get("evidence", "E001")
        self.assertEqual((e["spec"], e["hypothesis"]), ("S001", "H1"))
        self.run_ok("conclude", "S001", "H1", "supported", "--evidence", "E001")
        self.assertEqual(state.Project(self.root).validate(), [])

    def test_stale_artifact_propagates_to_conclusion_and_dependents(self):
        self.run_ok("add", "spec", *SPEC)
        self.run_ok("freeze", "S001")
        self.run_ok("add", "task", "title=fit", "spec=S001", "tests_hypothesis=H1")
        self.run_ok("add", "task", "title=write up", "depends_on=T001")
        out = self.root / "fit.tsv"
        out.write_text("slope\t-0.2\n")
        self.run_ok("claim", "T001")
        self.run_ok("done", "T001", "--evidence", "slope -0.2", "--level", "analysis",
                    "--outcome", "supports", "--artifacts", "fit.tsv")
        self.run_ok("conclude", "S001", "H1", "supported", "--evidence", "E001")
        out.write_text("slope\t0.1\n")  # regenerated after a bug fix
        problems = " | ".join(state.Project(self.root).validate())
        self.assertIn("artifact changed", problems)
        self.assertIn("S001/H1 conclusion rests on stale", problems)
        self.assertIn("T001 done but all its evidence is stale", problems)
        packet, _ = state.build_packet(state.Project(self.root), "T002", budget=1600)
        self.assertIn("[STALE: artifact changed", packet)

    def test_amendment_is_recorded_and_requires_fresh_evidence(self):
        self.run_ok("add", "spec", *SPEC)
        self.run_ok("freeze", "S001")
        self.run_ok("add", "evidence", "spec=S001", "hypothesis=H1", "level=analysis",
                    "outcome=supports", "summary=early")
        self.assertNotEqual(cli(self.root, "amend", "S001", "acceptance=x").returncode, 0)  # reason
        self.run_ok("amend", "S001", "acceptance=CI excludes 0 after batch correction",
                    "--reason", "PI decision D004 before unblinding")
        spec = state.Project(self.root).get("spec", "S001")
        self.assertTrue(spec["amendments"][0]["refrozen"])
        self.assertIn("after freezing", cli(self.root, "conclude", "S001", "H1", "supported",
                                            "--evidence", "E001").stderr)
        self.run_ok("amend", "S001", "status=closed", "--reason", "superseded by S002")
        self.assertEqual(state.Project(self.root).validate(), [])

    def test_exploratory_work_needs_no_freeze_or_hypothesis(self):
        self.run_ok("add", "spec", "kind=exploratory", "title=look", "question=what is there?",
                    "stopping_rule=two days")
        self.run_ok("add", "task", "title=plots", "spec=S001")
        self.run_ok("claim", "T001")
        self.run_ok("done", "T001", "--evidence", "bimodal depth", "--level", "analysis")
        self.assertEqual(state.Project(self.root).validate(), [])

    def test_listed_humans_protect_decisions_and_hand_edits_are_flagged(self):
        meta = json.loads((self.root / ".agentg/state/project.json").read_text())
        meta["humans"] = ["Nick"]
        (self.root / ".agentg/state/project.json").write_text(json.dumps(meta))
        self.run_ok("add", "decision", "question=Use real data?")
        self.assertIn("agents must not decide", cli(self.root, "decide", "D001", "--choice", "yes",
                                                    "--by", "claude").stderr)
        path = self.root / ".agentg/state/decisions/D001.json"
        record = json.loads(path.read_text())
        record.update(status="decided", decision="yes", by="Nick")
        path.write_text(json.dumps(record))
        self.assertIn("D001 decided without a logged `decide`",
                      " ".join(state.Project(self.root).validate()))

    def test_deactivation_is_deleting_state_only(self):
        (self.root / "analysis.py").write_text("print(1)\n")
        self.run_ok("add", "task", "title=x")
        self.run_ok("dashboard")
        written = {p.relative_to(self.root).parts[0] for p in self.root.rglob("*") if p.is_file()}
        self.assertEqual(written, {".agentg", "analysis.py"})


class ReviewFindings(unittest.TestCase):
    """Regression tests for defects reproduced by the independent review."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        state.init_state(self.root, "r", apply=True)
        self.p = state.Project(self.root)
        self.p.add("spec", dict(kind="hypothesis", title="t", question="q", alternatives="a",
                                controls="c", acceptance="x",
                                hypotheses="H1: s => p"))

    def ev(self, outcome, **kw):
        return self.p.add("evidence", dict(spec="S001", hypothesis="H1", level="analysis",
                                           outcome=outcome, summary=outcome, **kw))["id"]

    def test_correction_cannot_launder_pre_freeze_evidence(self):
        early = self.ev("supports")
        self.p.freeze("S001")
        fixed = self.ev("supports", supersedes=early)
        with self.assertRaisesRegex(state.StateError, "after freezing"):
            self.p.conclude("S001", "H1", "supported", [fixed])
        with self.assertRaisesRegex(state.StateError, "must keep"):
            self.p.add("evidence", dict(level="analysis", summary="x", spec="S001",
                                        hypothesis="H2", supersedes=fixed))

    def test_conclude_rejects_superseded_and_contradicted_evidence_and_silent_revision(self):
        self.p.freeze("S001")
        old = self.ev("supports")
        self.ev("inconclusive", supersedes=old)
        with self.assertRaisesRegex(state.StateError, "superseded"):
            self.p.conclude("S001", "H1", "supported", [old])
        good = self.ev("supports")
        self.ev("refutes")
        with self.assertRaisesRegex(state.StateError, "points the other way"):
            self.p.conclude("S001", "H1", "supported", [good])
        self.p.conclude("S001", "H1", "inconclusive", [good])
        with self.assertRaisesRegex(state.StateError, "--revise"):
            self.p.conclude("S001", "H1", "inconclusive", [good])
        self.p.conclude("S001", "H1", "inconclusive", [good], revise=True)

    def test_superseded_link_is_derived_not_stored(self):
        first = self.ev("inconclusive")
        self.ev("inconclusive", supersedes=first)
        stored = json.loads((self.root / f".agentg/state/evidence/{first}.json").read_text())
        self.assertNotIn("superseded_by", stored)
        self.assertEqual(state.Project(self.root).get("evidence", first)["superseded_by"], "E002")

    def test_packets_never_exceed_budget_and_keep_priority(self):
        for i in range(12):
            self.p.add("task", dict(title=f"dep {i}"))
            tid = f"T{i + 1:03d}"
            self.p.transition(tid, "claimed", owner="a")
            self.p.add("evidence", dict(task=tid, summary="result " * 20))
            self.p.transition(tid, "done")
        self.p.add("task", dict(title="final", depends_on=",".join(f"T{i:03d}" for i in range(1, 13)),
                                role="validation-engineer", skills="independent-validation"))
        self.p.get("task", "T013")["handoff"] = "resume at step 3"
        _, base = state.build_packet(self.p, "T013", budget=100000)
        essential = base["included"]["task"] + base["included"]["constitution"] + base["included"]["handoff"]
        for budget in range(essential + 60, essential + 3000, 37):
            text, stats = state.build_packet(self.p, "T013", budget=budget)
            self.assertLessEqual(state.tokens(text), budget)
            self.assertIn("resume at step 3", text)  # handoff is essential
            if "role:validation-engineer" in stats["omitted"]:
                self.assertNotIn("skill:independent-validation", stats["included"])
        with self.assertRaisesRegex(state.StateError, "never truncated"):
            state.build_packet(self.p, "T013", budget=0)

    def test_missing_artifacts_duplicate_hypotheses_and_bad_tests_hypothesis_refused(self):
        with self.assertRaisesRegex(state.StateError, "artifact not found"):
            self.p.add("evidence", dict(summary="x", artifacts="nope.tsv"))
        with self.assertRaisesRegex(state.StateError, "duplicate hypothesis"):
            self.p.add("spec", dict(kind="hypothesis", title="t", question="q", alternatives="a",
                                    controls="c", acceptance="x", hypotheses="H1: a => b; H1: c => d"))
        with self.assertRaisesRegex(state.StateError, "tests_hypothesis"):
            self.p.add("task", dict(title="t", spec="S001", tests_hypothesis="false"))

    def test_failed_worktree_claim_does_not_strand_task(self):
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp) / "repo"
            repo.mkdir()
            git(repo, "init", "-q")
            state.init_state(repo, "w", apply=True)
            cli(repo, "add", "task", "title=w")
            git(repo, "add", "-A")
            git(repo, "commit", "-q", "-m", "seed")
            git(repo, "branch", "agentg/T001")  # left over from an earlier attempt
            result = cli(repo, "claim", "T001", "--worktree")
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(state.Project(repo).get("task", "T001")["status"], "todo")


if __name__ == "__main__":
    unittest.main()
