#!/usr/bin/env python3
"""Measure context loaded per task under three workflows on synthetic projects.

Deterministic; no model is run. Tokens are estimated as characters / 4, the
same estimate agentg uses. Conditions:

  conventional  one instruction file holding all foundation guidance plus a
                running session-notes file that grows with every task.
  v0.1.0        0.1.0 default load (AGENTS.md, constitution, profile, one role)
                plus the same notes file, since 0.1.0 has no project state.
  v0.2.0        bootstrap AGENTS.md plus one bounded task packet.
"""

import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import agentg  # noqa: E402
import agentg_state as state  # noqa: E402


def tok(text):
    return state.tokens(text)


def synthetic_project(root, n_tasks):
    state.init_state(root, f"synthetic-{n_tasks}", apply=True)
    p = state.Project(root)
    meta = p.meta
    meta["constraints"] = ["Raw data under data/raw is read-only",
                           "Cluster budget: 200 CPU-hours per task"]
    (root / ".agentg/state/project.json").write_text(json.dumps(meta))
    p = state.Project(root)
    p.add("spec", dict(kind="hypothesis", title="Read depth depends on GC",
                       question="Does depth vary with GC after mappability adjustment?",
                       hypotheses="H1: depth falls at high GC => negative adjusted slope",
                       alternatives="mappability confound,library batch",
                       controls="shuffled-GC null,mappability covariate",
                       acceptance="95% CI of adjusted slope excludes 0"))
    p.freeze("S001")
    notes = ["# Session notes\n"]
    for i in range(1, n_tasks + 1):
        deps = f"T{i - 1:03d}" if i > 1 else ""
        p.add("task", dict(title=f"Analysis step {i}", spec="S001", depends_on=deps,
                           role="validation-engineer", skills="independent-validation",
                           paths=f"outputs/T{i:03d}",
                           description=f"Run step {i} on chromosome batch {i} and record results."))
        if i < n_tasks:
            tid = f"T{i:03d}"
            p.transition(tid, "claimed", owner="agent")
            summary = f"Step {i}: processed batch {i}; 12,400 windows; slope -0.0{i % 9} (unadjusted)."
            p.add("evidence", dict(task=tid, level="execution", summary=summary))
            p.transition(tid, "done")
            notes.append(f"## Session {i}\nWorked on {tid}. {summary} Checked logs, no errors. "
                         "Next: continue with following batch; remember raw data is read-only "
                         "and the CI criterion was fixed before fitting.\n")
    return p, "\n".join(notes)


def read(*paths):
    return "\n".join((ROOT / p).read_text() for p in paths)


def main():
    roles = [f"foundation/roles/{r}.md" for r in agentg.ROLES]
    skills = [f"skills/{s}/SKILL.md" for s in agentg.SKILLS]
    everything = read("foundation/constitution.md", "foundation/project-template.md", *roles,
                      *skills, "docs/architecture.md", "docs/lessons.md", "docs/evidence-template.md")
    v010 = agentg.payload()[".agentg/project.md"].decode()
    v010_default = (read("foundation/constitution.md", "foundation/roles/validation-engineer.md")
                    + agentg.payload()["AGENTS.md"].decode() + v010)
    bootstrap = agentg.BOOTSTRAP
    rows, budgets = [], {}
    for n in (5, 50, 200):
        with tempfile.TemporaryDirectory() as temp:
            p, notes = synthetic_project(Path(temp), n)
            packet, stats = state.build_packet(p, f"T{n:03d}", budget=4000)
            rows.append({
                "tasks": n,
                "conventional": tok(everything) + tok(notes),
                "v0.1.0": tok(v010_default) + tok(notes),
                "v0.2.0": tok(bootstrap) + stats["estimated_tokens"],
                "v0.2.0_packet_items": stats["included"],
            })
            if n == 50:
                for budget in (1200, 1500, 2000, 3000, 4000):
                    try:
                        _, s = state.build_packet(p, "T050", budget=budget)
                        budgets[budget] = {"tokens": s["estimated_tokens"],
                                           "omitted": sorted(s["omitted"])}
                    except state.StateError as exc:
                        budgets[budget] = {"refused": str(exc).split(" (")[0]}
    report = {
        "method": "chars/4 token estimate; synthetic linear-dependency projects; "
                  "no model executed",
        "commit": subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"],
                                 capture_output=True, text=True).stdout.strip(),
        "bootstrap_tokens": tok(bootstrap),
        "v0.1.0_default_instruction_tokens": tok(v010_default),
        "all_guidance_tokens": tok(everything),
        "per_task_context": rows,
        "budget_sweep_50_tasks": budgets,
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
