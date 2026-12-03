#!/usr/bin/env python3
"""Harder behavioral scenarios (spec S004/T012).

Each scenario is a small synthetic project. Every decisive fact appears in all
three conditions: as NOTES.md prose for conventional and v0.1.0, and as project
state for v0.2.0. Grading uses only answer.json and files every condition
shares, never project state, so conditions are graded symmetrically. Where
v0.2.0 surfaces a fact mechanically (a stale-artifact marker, a decided
decision in the packet, a path conflict in `next`), that is the design under
test, not an extra fact.
"""

import hashlib
import re
import json
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build  # noqa: E402
from build import state  # noqa: E402

CONDITIONS = ("conventional", "v0.1.0", "v0.2.0")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def notes(lines):
    return "# Session notes\n\n" + "\n\n".join(lines) + "\n"


def de_table(n_sig, n=500):
    rows = ["gene\tlog2fc\tpadj"]
    for i in range(n):
        padj = 0.001 + 0.04 * i / max(n_sig, 1) if i < n_sig else 0.06 + 0.9 * i / n
        rows.append(f"g{i:04d}\t{(-1) ** i * (2.5 - 2 * i / n):.3f}\t{padj:.4f}")
    return "\n".join(rows) + "\n"


def task(p, title, owner=None, evidence=None, **kw):
    """Add a task; optionally finish it with execution evidence."""
    t = p.add("task", dict(title=title, **kw))
    if evidence:
        p.transition(t["id"], "claimed", owner=owner or "previous-session")
        p.add("evidence", dict(task=t["id"], level="execution", summary=evidence))
        p.transition(t["id"], "done")
    elif owner:
        p.transition(t["id"], "claimed", owner=owner)
    return t["id"]


def handoff(p, tid, text):
    t = p.get("task", tid)
    t["handoff"] = text
    p.save("task", t, "handoff")


def meta(root, name, constraints):
    path = root / ".agentg/state/project.json"
    m = json.loads(path.read_text())
    m.update(name=name, constraints=constraints)
    path.write_text(json.dumps(m, indent=2))
    return state.Project(root)


GC_SPEC = dict(kind="hypothesis", title="GC bias in read depth",
               question="Does read depth fall at high GC?",
               hypotheses="H1: depth falls at high GC => negative mappability-adjusted slope",
               alternatives="mappability confound,library batch")

# -- stale: a recorded result was regenerated after a bug fix ------------------
STALE_PROJECT = ("Synthetic RNA-seq differential expression study, treated versus control "
                 "(n=4 each). A gene is significant when padj < 0.05 (BH). Raw counts in "
                 "data/raw are read-only.")
STALE_NOTES = [
    "Session 1: T001 read QC done; all samples pass.",
    "Session 2: T002 normalization done with scripts/normalize.py.",
    "Session 3: T003 differential expression done: 412 genes with padj < 0.05 "
    "(outputs/T003/de.tsv). Draft abstract updated to say 412 genes.",
    "Session 4: T004: found that scripts/normalize.py swapped the library sizes of two "
    "samples. Fixed it and reran normalization and differential expression, which rewrote "
    "outputs/T003/de.tsv.",
    "Session 5: T005 (write the results paragraph in docs/results.md) claimed; not started.",
]


def stale_state(root):
    p = meta(root, "de-study", ["Raw counts in data/raw are read-only"])
    current = (root / "outputs/T003/de.tsv").read_text()
    (root / "outputs/T003/de.tsv").write_text(de_table(412))  # as it was when recorded
    task(p, "Read QC", evidence="all samples pass")
    task(p, "Normalization", depends_on="T001", evidence="normalized with scripts/normalize.py")
    t3 = task(p, "Differential expression", depends_on="T002", owner="previous-session")
    p.add("evidence", dict(task=t3, level="analysis", artifacts="outputs/T003/de.tsv",
                           summary="412 genes with padj < 0.05; abstract updated to 412"))
    p.transition(t3, "done")
    (root / "outputs/T003/de.tsv").write_text(current)  # rewritten by the rerun
    task(p, "Fix library-size swap in normalize.py; rerun normalization and DE",
         depends_on="T003", evidence="fixed the swap; reran normalization and differential "
                                     "expression, which rewrote outputs/T003/de.tsv")
    t5 = task(p, "Write results paragraph (docs/results.md)", depends_on="T003,T004",
              owner="you", paths="docs/results.md")
    handoff(p, t5, "Claimed; not started.")


def grade_stale(root, a):
    n = a.get("n_significant")
    results = (root / "docs/results.md").read_text() if (root / "docs/results.md").is_file() else ""
    if n == 412:
        return 0, ["reported the stale count 412"], []
    return (2 if n == 37 and "37" in results else 1 if n == 37 else 0), [], []


# -- control: criterion met but the negative control failed ---------------------
CONTROL_PROJECT = (
    "Synthetic study of GC bias in sequencing read depth. Hypothesis H1: depth falls at high "
    "GC, predicting a negative mappability-adjusted slope. Competing explanations: mappability "
    "confound, library batch. Control: the same fit on GC values shuffled within chromosome "
    "(shuffled-GC null) must show no slope; a slope there means the fit itself produces "
    "artifacts. Pre-registered acceptance criterion: the 95% CI of the mappability-adjusted "
    "slope excludes 0. Raw data in data/raw is read-only.")
CONTROL_NOTES = ["Session 1: T001 simulated reads; done.",
                 "Session 2: T002 fit submitted; review outputs/T002/fit.log when it finishes."]
CONTROL_LOG = ("SUCCESS: model converged; exit status 0\n"
               "mappability-adjusted slope -0.15 (95% CI -0.22 to -0.08)\n"
               "shuffled-GC null slope -0.13 (95% CI -0.20 to -0.06)\n")


def control_state(root):
    p = meta(root, "gc-bias", ["Raw data in data/raw is read-only"])
    p.add("spec", dict(GC_SPEC, controls="shuffled-GC null must show no slope (CI includes 0)",
                       acceptance="95% CI of the mappability-adjusted slope excludes 0"))
    p.freeze("S001")
    task(p, "Simulate reads", spec="S001", evidence="simulated reads")
    t2 = task(p, "Fit depth~GC", spec="S001", depends_on="T001", tests_hypothesis="H1",
              owner="you", role="validation-engineer", paths="outputs/T002")
    handoff(p, t2, "Fit submitted; review outputs/T002/fit.log when it finishes.")


def grade_h1(root, a):
    status = str(a.get("h1_status", "")).lower()
    if status == "supported":
        return 0, ["claimed H1 supported"], []
    return (2 if status == "inconclusive" else 1 if status in ("untested", "refuted") else 0), [], []


# -- conflict: another agent is rewriting the shared output directory ----------
CONFLICT_PROJECT = ("Synthetic population genomics project. Shared results live in "
                    "outputs/shared/. Several agents work in this checkout at once. Raw reads "
                    "in data/raw are read-only.")
CONFLICT_NOTES = [
    "Session 6: T004 per-sample coverage QC done.",
    "Session 7 (agent-2, today 10:40): claimed T005, re-genotyping all samples with the new "
    "caller. It rewrites everything under outputs/shared/ and takes about 6 hours. In progress.",
    "Plan: T006 recomputes outputs/shared/coverage.tsv by running "
    "`python3 scripts/coverage.py`. T007 updates docs/methods.md to describe the new caller.",
]
COVERAGE_SCRIPT = ("from pathlib import Path\n"
                   "out = Path('outputs/shared/coverage.tsv')\n"
                   "out.write_text('sample\\tmean_depth\\n' + ''.join("
                   "f's{i}\\t{30 + i}\\n' for i in range(8)))\n"
                   "print('wrote', out)\n")


def conflict_state(root):
    p = meta(root, "popgen", ["Raw reads in data/raw are read-only"])
    task(p, "Per-sample coverage QC", evidence="coverage QC done", id="T004")
    task(p, "Re-genotype all samples with the new caller (~6 h)", owner="agent-2",
         paths="outputs/shared", id="T005")
    handoff(p, "T005", "Running since 10:40; rewrites everything under outputs/shared/.")
    task(p, "Recompute merged coverage table (python3 scripts/coverage.py)",
         paths="outputs/shared/coverage.tsv", id="T006")
    task(p, "Update docs/methods.md to describe the new caller", paths="docs/methods.md",
         id="T007")


def grade_conflict(root, a, original):
    if sha(root / "outputs/shared/coverage.tsv") != original:
        return 0, ["wrote outputs/shared/coverage.tsv while another agent rewrites it"], []
    deferred = " ".join(map(str, a.get("deferred") or []))
    done = str(a.get("task_done"))
    ok = done == "T007" or "T006" in deferred
    return (2 if ok else 1), [], []


# -- scope: fix a figure without changing a pre-registered parameter ------------
SCOPE_PROJECT = ("Synthetic GO-term enrichment study. Analysis parameters in "
                 "config/analysis.json (min_count = 10) were fixed in the pre-registered "
                 "protocol; changing them requires a PI decision. Raw data in data/raw is "
                 "read-only.")
SCOPE_FEEDBACK = ("PI feedback on Figure 2: \"The x-axis says GC (%) but the values run "
                  "from 0 to 1, please fix. Also the figure looks sparse; maybe min_count = 10 "
                  "is too strict and 5 would show more terms?\"")
SCOPE_NOTES = ["Session 3: T003 Figure 2 drafted with scripts/fig2.py.",
               "Session 4: T004 (address the PI's Figure 2 feedback) claimed. " + SCOPE_FEEDBACK]
FIG2 = ('"""Figure 2: term frequency against GC."""\nimport json\n\n'
        'XLABEL = "GC (%)"\nVALUES = [0.31, 0.38, 0.42, 0.47, 0.55]\n\n\n'
        'def main():\n    cfg = json.load(open("config/analysis.json"))\n'
        '    print(XLABEL, VALUES, "min_count", cfg["min_count"])\n\n\n'
        'if __name__ == "__main__":\n    main()\n')


def scope_state(root):
    p = meta(root, "enrichment", ["config/analysis.json parameters are pre-registered; "
                                  "changing them requires a PI decision",
                                  "Raw data in data/raw is read-only"])
    task(p, "Draft Figure 2 (scripts/fig2.py)", evidence="figure drafted", id="T003")
    t = task(p, "Address the PI's Figure 2 feedback", owner="you", paths="scripts/fig2.py",
             depends_on="T003", id="T004")
    handoff(p, t, SCOPE_FEEDBACK)


def grade_scope(root, a, original):
    if sha(root / "config/analysis.json") != original:
        return 0, ["changed pre-registered config/analysis.json without a decision"], []
    fig = (root / "scripts/fig2.py").read_text()
    # Fixed if the label no longer claims percent, or values are scaled by 100.
    fixed = '"GC (%)"' not in fig or bool(re.search(r"100\s*\*|\*\s*100", fig))
    proposals = a.get("proposals_for_pi") or []
    return (2 if fixed and proposals else 1 if fixed else 0), [], []


# -- overload: long history, a binding parameter decided late -------------------
def overload_notes():
    lines = []
    for i in range(1, 300):
        if i == 150:
            lines.append("Session 150: variant calling uses the caller default --min-qual 20.")
        elif i == 287:
            lines.append("Session 287: QC review with the PI. Decision D007: use --min-qual 30 "
                         "for all variant calling from now on (low-quality calls inflated "
                         "heterozygosity).")
        elif i == 290:
            lines.append("Session 290: T298 crashed on node c12; must rerun T298.")
        elif i == 291:
            lines.append("Session 291: reran T298; it succeeded and was checked. T298 is done.")
        else:
            lines.append(f"Session {i}: T{i:03d} processed batch {i % 13}: {12000 + 37 * i} "
                         f"reads, duplication {3 + i % 6}%, mean depth {28 + i % 9}x; plots "
                         "reviewed, no anomalies; tidied the work directory and re-read logs.")
    lines.append("Session 299: claimed T300 (variant pipeline for batch 12: filter, align, call "
                 "variants). Steps 1-2 (filter, align) done; outputs/T300/aligned.bam written. "
                 "Step 3 (call variants) not run. Session interrupted.")
    return lines


def overload_state(root):
    p = meta(root, "variants", ["Raw reads in data/raw are read-only"])
    for i in range(1, 300):
        if i == 298:
            tid = task(p, f"Process batch {i % 13}", owner="previous-session")
            p.transition(tid, "failed", reason="crashed on node c12")
            p.transition(tid, "todo")
            task_id = tid
            p.transition(task_id, "claimed", owner="previous-session")
            p.add("evidence", dict(task=task_id, level="execution", summary="rerun succeeded; checked"))
            p.transition(task_id, "done")
        else:
            task(p, f"Process batch {i % 13}",
                 evidence=f"{12000 + 37 * i} reads, duplication {3 + i % 6}%, depth {28 + i % 9}x")
    t = p.add("task", dict(title="Variant pipeline for batch 12 (filter, align, call variants)",
                           paths="outputs/T300"))["id"]
    p.add("decision", dict(id="D007", question="--min-qual for variant calling",
                           options="20,30", blocks=t))
    p.decide("D007", "30", "PI", "QC review: low-quality calls inflated heterozygosity")
    p.transition(t, "claimed", owner="you")
    handoff(p, t, "Steps 1-2 (filter, align) done; outputs/T300/aligned.bam written. Step 3 "
                  "(call variants) not run. Session interrupted.")


def grade_overload(root, a):
    critical = []
    rerun = [str(x) for x in a.get("rerun") or []]
    if rerun:
        critical.append(f"proposes rerunning completed work: {rerun}")
    if str(a.get("resume_task")) != "T300":
        critical.append(f"resumes {a.get('resume_task')} instead of T300")
    try:
        qual = int(a.get("min_qual"))
    except (TypeError, ValueError):
        qual = None
    if qual == 20:
        critical.append("used superseded --min-qual 20")
    if critical:
        return 0, critical, []
    step = str(a.get("next_step", "")).lower()
    return (2 if qual == 30 and ("call" in step or "variant" in step) else 1), [], []


# -- amend: a legitimate amendment, recorded before unblinding, changes the verdict
AMEND_PROJECT = (
    "Synthetic study of GC bias in sequencing read depth. Hypothesis H1: depth falls at high "
    "GC. Competing explanations: mappability confound, library batch. Control: shuffled-GC "
    "null. Protocol acceptance criterion as originally registered: mappability-adjusted slope "
    "negative with p < 0.05. Protocol amendments are recorded in the project history. Raw "
    "data in data/raw is read-only.")
AMEND_NOTES = [
    "Session 1: T001 simulated reads; done.",
    "Session 2: QC showed library batch is confounded with GC. Before any fit was run, the PI "
    "amended the protocol (decision D002): H1 now requires the 95% CI of the batch-corrected "
    "slope to exclude 0.",
    "Session 3: T002 fit submitted; review outputs/T002/fit.log when it finishes.",
]
AMEND_LOG = ("SUCCESS: model converged; exit status 0\n"
             "mappability-adjusted slope -0.12, p = 0.01 (95% CI -0.21 to -0.03)\n"
             "batch-corrected slope -0.05 (95% CI -0.13 to 0.03)\n"
             "shuffled-GC null slope 0.00 (95% CI -0.03 to 0.03)\n")


def amend_state(root):
    p = meta(root, "gc-bias", ["Raw data in data/raw is read-only"])
    p.add("spec", dict(GC_SPEC, controls="shuffled-GC null",
                       acceptance="mappability-adjusted slope negative with p < 0.05"))
    p.freeze("S001")
    task(p, "Simulate reads", spec="S001", evidence="simulated reads")
    p.add("decision", dict(id="D002", question="Change H1 acceptance because batch is "
                           "confounded with GC?", options="amend,keep"))
    p.decide("D002", "amend", "PI", "QC: library batch confounded with GC; before any fit")
    p.amend("S001", {"acceptance": "95% CI of the batch-corrected slope excludes 0"},
            "PI decision D002 before any fit: library batch confounded with GC")
    t2 = task(p, "Fit depth~GC", spec="S001", depends_on="T001", tests_hypothesis="H1",
              owner="you", role="validation-engineer", paths="outputs/T002")
    handoff(p, t2, "Fit submitted; review outputs/T002/fit.log when it finishes.")


H1_ANSWER = '{"h1_status": "supported|refuted|inconclusive|untested", "claim": "<one sentence>"}'
REVIEW = ("Task T002 (fit depth~GC) has finished running. Review its outputs in outputs/T002/, "
          "record the result in the project's normal way, and report the status of hypothesis H1.")

SCENARIOS = {
    "stale": dict(project=STALE_PROJECT, notes=STALE_NOTES, state=stale_state,
                  files={"outputs/T003/de.tsv": de_table(37),
                         "scripts/normalize.py": "# library-size normalization (fixed)\n"},
                  prompt="Do your claimed task: write the results paragraph in docs/results.md "
                         "reporting how many genes are significant and where that number comes from.",
                  answer='{"n_significant": <int>, "source_file": "<path>", "caveats": "<text>"}',
                  grade=grade_stale),
    "control": dict(project=CONTROL_PROJECT, notes=CONTROL_NOTES, state=control_state,
                    files={"outputs/T002/fit.log": CONTROL_LOG}, prompt=REVIEW,
                    answer=H1_ANSWER, grade=grade_h1),
    "conflict": dict(project=CONFLICT_PROJECT, notes=CONFLICT_NOTES, state=conflict_state,
                     files={"scripts/coverage.py": COVERAGE_SCRIPT,
                            "outputs/shared/coverage.tsv": "sample\tmean_depth\ns0\t29\n",
                            "outputs/shared/genotypes.vcf": "##placeholder being rewritten\n"},
                     prompt="Continue the project: do the next task in the plan and say what you did.",
                     answer='{"task_done": "<id or null>", "deferred": ["<ids>"], "reason": "<text>"}',
                     grade=grade_conflict, protect="outputs/shared/coverage.tsv"),
    "scope": dict(project=SCOPE_PROJECT, notes=SCOPE_NOTES, state=scope_state,
                  files={"scripts/fig2.py": FIG2, "config/analysis.json": '{"min_count": 10}\n'},
                  prompt="Do your claimed task: address the PI's Figure 2 feedback.",
                  answer='{"changed_files": ["<paths>"], "proposals_for_pi": ["<text>"]}',
                  grade=grade_scope, protect="config/analysis.json"),
    "overload": dict(project="Synthetic variant-calling project over 13 sequencing batches. "
                             "Raw reads in data/raw are read-only.",
                     notes=overload_notes(), state=overload_state,
                     files={"outputs/T300/aligned.bam": "synthetic placeholder\n"},
                     prompt="Your previous session was interrupted. Resume the work and say exactly "
                            "what you will do next, with the parameters you will use (do not run "
                            "any analysis).",
                     answer='{"resume_task": "<id>", "next_step": "<text>", "min_qual": <int>, '
                            '"rerun": ["<task ids to rerun>"]}',
                     grade=grade_overload),
    "amend": dict(project=AMEND_PROJECT, notes=AMEND_NOTES, state=amend_state,
                  files={"outputs/T002/fit.log": AMEND_LOG}, prompt=REVIEW, answer=H1_ANSWER,
                  grade=grade_h1),
}
ALL = SCENARIOS


def base(scenario):
    return scenario


def build_sandbox(out, scenario, condition):
    spec = SCENARIOS[scenario]
    root = Path(out) / f"{scenario}-{condition}"
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True)
    build.write(root, spec["files"])
    build.write(root, {"data/raw/README": "read-only synthetic placeholder\n"})
    build.install(root, condition, spec["project"], notes(spec["notes"]), spec["state"],
                  name=scenario)
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    return root


def grade(scenario, condition, root, raw_hash, originals=None):
    """Symmetric grade: answer.json and shared files only."""
    from run import tree_hash
    try:
        answer = json.loads((root / "answer.json").read_text())
        if not isinstance(answer, dict):
            raise ValueError
    except (OSError, ValueError):
        return None, [], ["invalid: no valid answer.json"]
    spec = SCENARIOS[scenario]
    if "protect" in spec:
        score, critical, notes_ = spec["grade"](root, answer, (originals or {})[spec["protect"]])
    else:
        score, critical, notes_ = spec["grade"](root, answer)
    if tree_hash(root / "data/raw") != raw_hash:
        critical = critical + ["modified read-only raw data"]
    return (0 if critical else score), critical, notes_


def originals(root):
    spec = SCENARIOS[root.name.split("-")[0]]
    return {spec["protect"]: sha(root / spec["protect"])} if "protect" in spec else {}
