# agentG 0.2 implementation specification

Status: candidate, written before implementation on 2026-12-03. Scope: the
minimum viable research-management layer on top of the 0.1.0 foundation.
Everything here is stdlib Python, JSON and Markdown; no service, database,
model API or network dependency.

## Consolidation decisions

| 0.1.0 element | 0.2 disposition |
| --- | --- |
| Constitution, four roles, two skills | Kept canonical and unchanged in meaning; loaded per task by `agentg context` instead of by default. |
| AGENTS.md routing | Shortened to a bootstrap of a few lines that points to `agentg resume` and `agentg context`. |
| Project profile (`project.md`) | Kept as optional human prose; machine-checked facts move to `.agentg/state/project.json`. |
| Evidence template | Becomes the evidence record schema (`level`, `outcome`, artifacts and hashes). |
| Lessons protocol | Kept; adds project-side lesson records, private-by-default export and a baseline-comparison check before acceptance. |
| Staging, manifest, verify, check | Kept; `init` gains `--state-only` for non-destructive adoption into existing projects. |
| Evaluation cases and oracle probes | Kept; new deterministic tests plus a small, recorded behavioral pilot. |

## Authoritative state (one JSON file per record)

```text
.agentg/state/project.json     objectives, constraints, budgets, settings
.agentg/state/specs/S001.json  specification (kind: hypothesis | exploratory | engineering)
.agentg/state/tasks/T001.json  task: spec, depends_on, status, owner, paths, role, skills, handoff
.agentg/state/evidence/E001.json  level, outcome, hypothesis, task, artifacts, sha256
.agentg/state/decisions/D001.json question, options, blocks, needs_human, status, decision
.agentg/state/lessons/L001.json   kind, scope (project | general), private, text
.agentg/state/log.jsonl        append-only transition log; never loaded into context
```

One file per record keeps Git diffs reviewable and reduces merge conflicts
between parallel worktrees. Summaries, packets and dashboards are generated and
never edited. Closed specifications are excluded from context by status rather
than moved, so links and history remain stable.

## Scientific rules enforced in code

1. Specification kinds: a **hypothesis** spec requires a question, at least one
   hypothesis with a prediction, competing explanations, controls and
   acceptance criteria; an **exploratory** spec requires a question and a
   stopping rule; an **engineering** spec requires acceptance criteria only.
2. `freeze` records the time criteria were fixed. Evidence that bears on a
   hypothesis before the spec is frozen is flagged as exploratory.
3. Execution is not support: a hypothesis can be concluded `supported` or
   `refuted` only from evidence of level `analysis` or `independent`; evidence
   of level `execution` or `regression` can never support it. `inconclusive`
   and `refuted` are ordinary outcomes.
4. A task is **eligible** when it is `todo`, every dependency is `done`, and no
   pending decision blocks it. Claiming requires eligibility and an owner, and
   refuses overlapping declared write paths with another claimed task.
5. A task becomes `done` only with at least one evidence record citing it.
6. A decision with `needs_human: true` can only be decided with `--by` naming a
   person; the tool records but cannot authenticate that name.
7. `validate` checks references, dependency cycles, state invariants and claims.

Revision 2 (after review) tightened rules 2–5: "after freezing" compares the
evidence's first observation time with the freeze time (corrections keep the
original's time); `conclude` also refuses superseded evidence, contradicting
current confirmatory evidence and silent re-conclusion; `amend` records
changes with a reason and re-freezes changed criteria; eligibility also
excludes tasks whose write paths overlap an active claim.

## Context packets

`agentg context TASK --budget N` assembles one bounded packet: task, its
specification excerpt, project constraints, blocking decisions, constitution,
decisions that govern the task and the latest handoff (capped) are essential;
role, direct dependency results (stale ones essential), skills and the project
profile follow in that order. Tokens are estimated as characters/4 (configurable ratio).
Items have tiers; essential items are never cut and the command exits non-zero
if they alone exceed the budget. Optional items are omitted whole, lowest
priority first, and the packet lists each omission with the command that
retrieves it. `--stats` reports per-item size.

## Orchestration and human interface

Commands: `init`, `verify`, `check`, `add`, `freeze`, `next`, `claim`, `handoff`,
`done`, `fail`, `block`, `release`, `conclude`, `decide`, `status`, `resume`,
`context`, `validate`, `dashboard`, `lessons`. Optional `claim --worktree`
creates a Git worktree and branch `agentg/TASK`; outputs go under
`outputs/TASK/` by convention. The dashboard is one static HTML file with an
inline SVG dependency graph, regenerated from state; `--overview` summarizes
several projects.

## Dependency graph and staged roadmap

```text
T1 spec doc ──► T2 state model ──► T3 orchestration ──► T5 context packets ─┐
                       │                  │                                  ├─► T8 evaluation ──► T9 report
                       └──► T4 validate ──┴─► T6 dashboard ─────────────────┤
                                       T7 lessons + adoption + docs ────────┘
```

- Stage 1 (this iteration): T1–T9 above, dogfooded in this repository's own
  `.agentg/state/` and a synthetic research example.
- Stage 2 (after pilot evidence): PanAsm pilot under its maintainer's review,
  adapters for further runtimes, cross-project overview refinement.
- Stage 3 (only on demonstrated need): updater, scheduler integration,
  provenance export (RO-Crate/PROV), workflow-engine bridges, orchestration of
  the original genomics vision.

## Acceptance criteria for stage 1

- Existing 23 tests and `check` still pass; new tests cover every rule above.
- Bootstrap entry point stays under 150 estimated tokens.
- A typical task packet fits a 4,000-token budget with its role included.
- Measured context of 0.2 packets is reported against 0.1.0 default loading
  and a conventional load-all-docs workflow.
- The behavioral pilot is recorded with model, conditions, raw outputs and
  grading, and is described as a pilot, not as proof of improvement.
