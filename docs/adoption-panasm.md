# PanAsm pilot plan (agentG 0.2.0 candidate)

Status: **approved for a bounded pilot** by the maintainer on 2026-12-03
(decision D001 in `.agentg/state/decisions/D001.json`). The approval covers
this pilot only. It is not a release, a merge into `main`, or a licence.
agentG was developed on a different cluster from PanAsm. This repository does
not contain or change anything from PanAsm, and every PanAsm-specific fact
below is to be confirmed in the pilot's first session.

## 1. Get and verify the pinned agentG (on the PanAsm machine)

The pin is the commit that recorded the D001 approval. Its subject line is
"chore: record maintainer approval of 0.2.0 for a bounded PanAsm pilot
(D001)". A document cannot contain the SHA of its own commit, so the full SHA
is not written in this repository. The maintainer passes it to the pilot
session. With the repository alone, find it by subject line. This stays
correct even if later commits change the branch or D001:

```sh
git clone https://github.com/Scrumpis/agentG.git ~/agentG && cd ~/agentG
PIN=$(git log --format=%H --grep='bounded PanAsm pilot (D001)' origin/dev/portable-foundation)
echo "$PIN"                       # one SHA; compare with the one the maintainer gave
git checkout --detach "$PIN"
python3 --version                 # 3.9 or newer; load a module if needed
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests   # 79 tests, ~1 min; needs git
python3 tools/agentg.py check
python3 tools/agentg.py validate
```

Agents run commands without an interactive shell, so give them a command on
`PATH` rather than an alias:

```sh
mkdir -p ~/bin && printf '#!/bin/sh\nexec python3 "$HOME/agentG/tools/agentg.py" "$@"\n' > ~/bin/agentg
chmod +x ~/bin/agentg    # make sure ~/bin is on PATH in the agent's environment
```

The agentG checkout is used read-only. Do not develop agentG there and do not
copy its `.agentg/state` (that is agentG's own development record) into
PanAsm. Record problems found in the pilot as lessons in PanAsm's state
(`agentg add lesson ...`); they are the input for the next agentG iteration.

## 2. Decisions for the maintainer during setup

1. ~~Approve 0.2.0 for a bounded pilot~~: approved (D001).
2. **Licence:** unchanged. There is none, and the GitHub repository is public,
   so others may read it but have no permission to reuse it. Your own pilot
   use does not need one.
3. **PanAsm scope:** branch name, the directories agents may write, data that
   must stay private, compute budget, and which scientific choices are yours
   alone. These become `constraints` and `needs_human` decisions.
4. **Who counts as a human** for decisions (`humans` in `project.json`).

## 3. Adoption in PanAsm (about 15 minutes, all reviewable in one diff)

```sh
cd /path/to/PanAsm && git switch -c agentg-pilot
agentg init . --state-only            # preview of project.json; writes nothing
agentg init . --state-only --apply    # writes .agentg/state/{project.json,.gitignore,.gitattributes}
echo '.agentg/build/' >> .gitignore   # generated dashboard; never commit it
```

Commands find the project from the current directory. From anywhere else, add
`--root /path/to/PanAsm` before the command name.

1. Edit `.agentg/state/project.json` (plain JSON; keep the other keys):
   ```json
   "objectives": ["Assemble and annotate the pangenome for ..."],
   "constraints": ["Raw reads under data/raw are read-only", "..."],
   "humans": ["<your name as you will type it in --by>"],
   ```
   `constraints` go into every task packet and are never cut. If `humans` is
   empty, any `--by` name is accepted for `needs_human` decisions; listing
   names restricts them. `outputs` is the directory under which each task
   writes `outputs/TASK/`. `context_budget_tokens` (default 4000) bounds
   packets.
2. Append the line that `init` prints to PanAsm's existing AGENTS.md or
   CLAUDE.md:
   `` Project state: run `agentg resume`, then `agentg context TASK` for a task packet. ``
   Leave everything else in those files alone.
3. Seed only current and next work. Values are `key=value` pairs, so quote any
   value that has spaces. List fields take commas, and `paths` are files or
   directories the task writes:
   ```sh
   agentg add task title="Assemble sample A" paths=outputs/T001,assemblies/A
   agentg add task title="QC sample A" depends_on=T001 paths=outputs/T002
   ```
   Use specs only where they help: `engineering` (acceptance criteria) for
   pipeline work, `exploratory` (question and stopping rule) for open-ended
   QC, `hypothesis` only for claims you intend to test, frozen before the run.
4. Commit with the full pinned agentG SHA in the message, then review the diff.

Existing notes, TODO files and instructions stay as they are. Move an item
into a task when you next touch it, then link to it rather than copying it.

## 4. Running the pilot (two to four weeks)

One task, start to finish:

```sh
agentg resume                 # state summary; start of every session
agentg next                   # tasks eligible now
agentg claim T001             # owner is $AGENTG_OWNER, default "agent"
agentg context T001           # the bounded packet the agent works from
agentg done T001 --evidence "N50 41 Mb; BUSCO 97.8%" --level analysis --artifacts outputs/T001/qc.tsv
agentg dashboard              # writes .agentg/build/dashboard.html
```

Evidence levels, from weakest: `execution` (it ran), `regression` (tests
passed), `analysis` (a result was checked against criteria), `independent`
(someone else reproduced or reviewed it). Only `analysis` and `independent`
can support or refute a hypothesis. Artifacts must exist, and they are hashed.

- Agents: `agentg resume` at session start; work from `agentg context TASK`;
  finish with `agentg done TASK --evidence "..." --level ...`. Set
  `AGENTG_OWNER` per agent when several run at once.
- Parallel assemblies or samples: give each task disjoint `paths`; use
  `claim --worktree` when the work changes code.
- You: check `agentg dashboard` and decide pending decisions with
  `agentg decide D… --choice … --by <your name>`.
- Record project lessons with `agentg add lesson` (private by default).
- The agent runtime, for example Claude Code under a different account, needs
  only shell access and the alias. agentG has no runtime or account dependency.

## 5. Success criteria (measured, decided in advance)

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
- Remove: delete the pointer line, `git rm -r .agentg/state`, delete
  `.agentg/build/` and the `.gitignore` line, or revert the adoption commits.
  agentG writes nothing else in PanAsm, apart from what `claim --worktree`
  creates (`git worktree list`; `git worktree remove`; delete the branch
  `agentg/TASK`). Outputs under `outputs/` are your project's results, so
  keep them or remove them as you would any others.
- Evidence and decisions made during the pilot remain readable in Git history.

## Known limitations to watch

- Human decisions are recorded, not authenticated; review `decide` commits.
- Path conflicts are checked only for tasks that declare `paths`.
- Artifacts are hashed whole; for multi-gigabyte assemblies, record a small
  summary file (for example a checksum list or QC table) as the artifact.
- The behavioral evaluations are synthetic and inconclusive. They measured no
  behavioral benefit and about a third more tokens per agentic run
  ([validation](validation.md)). The pilot is the first real test.
- agentG gets no new features during the pilot. Changes to agentG wait for
  the pilot's lessons.
