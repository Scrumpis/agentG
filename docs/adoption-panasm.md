# PanAsm pilot adoption plan

Status: plan only. PanAsm was not found on this machine, and it has not been
inspected or changed. Every PanAsm fact below is a question to answer at the
start of the pilot, not an assumption. Starting the pilot is blocked on
decision D001 in agentG's own state (approval of 0.2 policy and licensing).

## Principles

- Additive and reviewable: one new state file, one pointer line, all in a
  branch the maintainer reviews. No existing instructions, skills, tests,
  data or history are rewritten.
- Reversible: deleting `.agentg/state/` or reverting the commit fully
  removes agentG.
- Measured: record context, interruptions, unsupported-claim catches and
  human-intervention counts, so the pilot can show whether agentG helps.

## Steps

1. **Inspect (read-only).** List PanAsm's instruction files (AGENTS.md,
   CLAUDE.md, skills, agent definitions), tests, data locations and their
   sensitivity, branch policy, compute environment, and current open work.
   Record unknowns. Gate: the maintainer confirms scope, write paths and
   anything that must stay private.
2. **Branch.** Create `agentg-pilot` in PanAsm. Run
   `agentg init . --state-only` (preview), then `--apply`. Fill
   `project.json` objectives and binding constraints (for example read-only
   raw reads, scheduler budget, embargoed results) from step 1. No full
   bundle; packets use the pinned agentG checkout.
3. **Pointer.** Append one line to the existing AGENTS.md (or CLAUDE.md):
   "Project state: run `agentg resume`, then `agentg context TASK`." Pin the
   agentG revision used in the commit message.
4. **Seed only active work.** Create tasks for in-flight work and the next
   steps, not for history. Use `engineering` specs for pipeline work, an
   `exploratory` spec with a stopping rule for open-ended assembly QC, and a
   `hypothesis` spec only where a claim will be tested (for example
   comparisons between assemblers or parameter choices). Freeze criteria
   before running comparisons. Add `needs_human` decisions for scientific
   choices that the maintainer owns.
5. **Run two weeks of normal work** with at least two runtimes (for example
   Claude and Codex) and one session resumed after an interruption. Use
   `claim --worktree` for independent assemblies or samples whose outputs
   are separate.
6. **Measure.** Packet sizes (`agentg context T --stats`), validation
   findings, blocked premature claims, human-decision latency, and the
   maintainer's time spent on state upkeep versus time saved.
7. **Review.** Record project lessons (`private` by default). Export only
   lessons the maintainer clears. Decide whether to keep, adjust or revert.

## Risks to watch

- Upkeep burden: if state edits feel like a second job, cut fields rather than
  adding prompts.
- Duplicate truth: PanAsm's existing notes or TODO files may overlap with
  tasks. Pick one per item and link to it rather than copying.
- Large outputs: hash small summary outputs, not multi-gigabyte assemblies;
  record paths and revisions for the rest.
- Human gates are recorded, not authenticated; review decisions in Git.
