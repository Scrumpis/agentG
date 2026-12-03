# PanAsm pilot plan (agentG 0.2.0 candidate)

Status: ready to start once the decisions below are made. PanAsm was not found
on this machine and has not been inspected or changed; every PanAsm fact here
is a question for its first step.

## Decisions required before the pilot

1. **Approve 0.2.0 for a bounded pilot** (D001 in agentG's state): the
   constitution, roles and the code-enforced rules in
   [architecture.md](architecture.md). Approval covers the pilot, not a release.
2. **Licence.** agentG has none. A private pilot in your own repositories does
   not need one; sharing agentG with anyone else does.
3. **PanAsm scope:** branch name, which directories agents may write, data
   that must stay private, compute budget, and which scientific choices are
   yours alone (these become `needs_human` decisions).
4. **Who counts as a human** for decisions (`humans` in `project.json`).
5. **Pin:** which agentG commit the pilot uses (recommended: the commit that
   contains this file).

## Adoption (about 15 minutes, all reviewable in one diff)

```sh
alias agentg='python3 /path/to/agentG/tools/agentg.py'   # pinned checkout
cd /path/to/PanAsm && git switch -c agentg-pilot
agentg init . --state-only            # preview: lists one file, writes nothing
agentg init . --state-only --apply    # .agentg/state/{project.json,.gitignore,.gitattributes}
```

1. Edit `.agentg/state/project.json`: `objectives` (one or two lines),
   `constraints` (binding rules, for example "raw reads are read-only"),
   `humans`, and optionally `context_budget_tokens`.
2. Append one line to PanAsm's existing AGENTS.md or CLAUDE.md:
   `Project state: run agentg resume, then agentg context TASK.`
   Leave everything else in those files alone.
3. Seed only current and next work: `agentg add task title=... paths=...`.
   Use specs only where they help: `engineering` (acceptance criteria) for
   pipeline work, `exploratory` (question and stopping rule) for open-ended
   QC, `hypothesis` only for claims you intend to test, frozen before the run.
4. Commit with the pinned agentG commit in the message. Review the diff.

Existing notes, TODO files and instructions stay as they are. Move an item
into a task when you next touch it, then link to it rather than copying it.

## Running the pilot (two to four weeks)

- Agents: `agentg resume` at session start; work from `agentg context TASK`;
  finish with `agentg done TASK --evidence "..." --level ...`. Set
  `AGENTG_OWNER` per agent when several run at once.
- Parallel assemblies or samples: give each task disjoint `paths`; use
  `claim --worktree` when the work changes code.
- You: check `agentg dashboard` and decide pending decisions with
  `agentg decide D… --choice … --by <your name>`.
- Record project lessons with `agentg add lesson` (private by default).

## Success criteria (measured, decided in advance)

Keep agentG after the pilot only if all of the first three hold, and judge
the rest as evidence for the next iteration:

| Criterion | Measure | Threshold |
| --- | --- | --- |
| Upkeep cost | Your minutes per week spent on agentG state | < 30 min/week |
| Recovery | Sessions resumed after interruption or model switch without re-explaining context | ≥ 80% |
| No new harm | Unsupported claims, clobbered outputs or premature conclusions that agentG state made worse | 0 |
| Catches | Stale-evidence, path-conflict, gate or claim refusals that prevented a real mistake | count, with examples |
| Context | `agentg context T --stats` per task | ≤ budget; report median |
| Agent overhead | Tool calls and cost per task, from runtime logs | report; compare to the eval suite |
| Validated output | Tasks finished with analysis/independent evidence per researcher-hour | report |

Log upkeep minutes and notable catches as lessons, so the review is
reproducible from the state.

## Migration

Nothing in PanAsm is renamed or moved. To move to a newer agentG, re-pin the
checkout and run `agentg validate`; state is plain JSON and older records stay
readable. A full staged bundle (`agentg init` without `--state-only`) is not
needed for the pilot.

## Rollback

- Pause: remove the pointer line; the state stays inert.
- Remove: `git rm -r .agentg/state` (or revert the adoption commit). No other
  PanAsm file is touched by agentG, except branches and directories created by
  `claim --worktree`, which are listed by `git worktree list` and removed with
  `git worktree remove`.
- Evidence and decisions made during the pilot remain readable in Git history.

## Known limitations to watch

- Human decisions are recorded, not authenticated; review `decide` commits.
- Path conflicts are checked only for tasks that declare `paths`.
- Artifacts are hashed whole; for multi-gigabyte assemblies, record a small
  summary file (for example a checksum list or QC table) as the artifact.
- The behavioral evaluations are synthetic; the pilot is the first real test.
