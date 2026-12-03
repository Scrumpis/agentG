# Architecture and adoption

agentG 0.2.0 is a candidate foundation under active development. It is three
stdlib Python files, JSON records and Markdown guidance. It needs no agent
runtime, model API, service, database or network. Rules and rationale are in
[specification.md](specification.md); this page covers layout and use.

```text
foundation/constitution.md      shared principles (canonical policy)
foundation/roles/*.md           four task roles, loaded per task
skills/*/SKILL.md               portable workflows, loaded per task
tools/agentg.py                 CLI: staging, verify, check, state commands
tools/agentg_state.py           records, rules, eligibility, packets
tools/agentg_dashboard.py       static HTML views
.agentg/state/                  this repository's own development state
evals/                          cases, oracle probes, context and behavioral pilots
lessons/  docs/lessons.md       versioned improvement records and protocol
```

## Layers of context

1. **Bootstrap** (~105 tokens): the generated AGENTS.md. It routes to
   `agentg resume` and `agentg context TASK` and defers to existing local
   instructions.
2. **Task packet** (bounded; default 4,000 tokens): task, binding project
   constraints, relevant specification, blocking decisions and constitution
   are essential and never cut. Handoff, role, dependency results, skills and
   project profile are included in that order while they fit. Omitted items are
   listed with the command that retrieves them.
3. **On demand**: `agentg show ID`, the full docs, evaluation answer keys,
   `log.jsonl` and closed specifications. None of these is injected by default.

The handoff note is a single field that is replaced, not appended, so there
is no growing session summary. Earlier handoffs remain in `log.jsonl`.

## Daily workflow

```sh
alias agentg='python3 /path/to/agentG/tools/agentg.py'
export AGENTG_OWNER=codex-1           # optional; default owner is "agent"
agentg resume                         # after any interruption, compaction or model switch
agentg next                           # eligible tasks (dependencies, decisions, path conflicts)
agentg claim T004                     # add --worktree for an isolated branch
agentg context T004 > /tmp/T004.md    # hand to any agent or local model
agentg done T004 --evidence "slope -0.08 [-0.21, 0.05]" --level analysis --outcome inconclusive --artifacts outputs/T004/fit.tsv
agentg conclude S001 H1 inconclusive --evidence E007
agentg handoff T005 "what remains, where outputs are"
agentg amend S001 acceptance="..." --reason "PI decision D004 before unblinding"
agentg dashboard                      # .agentg/build/dashboard.html
```

Humans use the same commands; nothing requires an agent. Record keys are
plain `key=value` pairs and list fields accept commas. Evidence defaults to the
weakest level (`execution`), inherits its spec and hypothesis from the task,
and must name artifacts that exist. Artifacts are hashed; a later change marks
the evidence stale, and validation follows that to the conclusions and
finished tasks that rest on it, and packets of dependent tasks show it.

Scientific gates in code: `conclude` needs frozen criteria, current
analysis/independent evidence first observed after freezing, no current
confirmatory evidence pointing the other way, and `--revise` to replace an
earlier conclusion. A correction (`supersedes=E…`) keeps the original's target
and observation time, so it cannot turn exploratory evidence into
confirmatory evidence. `amend` records a reason and, if criteria change,
re-freezes them so only later evidence can settle the hypothesis. When
`project.json` lists `humans`, decisions marked `needs_human` accept only those
names; `validate` flags decisions, freezes and conclusions that have no
matching logged command (tamper evidence, not security).

The dashboard has objectives, decisions needing input, progress, the
dependency flowchart, active and waiting work, specifications, hypotheses,
findings (superseded ones labelled), evidence quality, figures and validation.
`--overview DIR...` writes a cross-project page and per-project pages next to
it; other projects are only read.

## Parallel work

- One checkout, several agents: every state change takes `.agentg/state/.lock`
  (a lock left by a crashed process expires after two minutes). Tasks whose
  write `paths` overlap an active claim are not eligible. Tasks without
  declared paths are not checked.
- Worktrees: `claim --worktree` commits the claim (only `.agentg/state`), then
  creates branch `agentg/TASK` under `<repo>-worktrees/`. If the branch already
  exists the claim is refused; if creation fails the claim is rolled back.
  Records created inside a linked worktree get the worktree name as an ID
  suffix (`E001-T004`), and `log.jsonl` merges by union, so merging task
  branches back does not conflict. Create specs and tasks in the coordinating
  checkout.

## Adoption

For an **existing project**, adoption is one previewed file:

```sh
agentg init /path/to/project --state-only          # preview; writes nothing
agentg init /path/to/project --state-only --apply  # adds .agentg/state/project.json
```

Then add a one-line pointer to the project's existing AGENTS.md or CLAUDE.md
in a reviewed commit. State-only adoption also writes `.agentg/state/.gitignore`
(lock and temporary files) and `.gitattributes` (union merge for the log). Existing instructions, knowledge and history are left
alone. Packets use the framework checkout's constitution and roles unless the
project stages its own copy.

For a **new project**, `agentg init PATH [--claude]` previews the full bundle;
`--apply` stages `.agentg/` policy copies, the bootstrap, discovery copies of
skills, a manifest with source hashes, and `project.json`. `--claude` adds
generated adapters (CLAUDE.md importing AGENTS.md; four agents whose auditor
roles are read-only). Existing guidance files, `.agentg/`, symlinked parents or
`..` components cause refusal before any write. `agentg verify PATH` detects
drift from the manifest; it is an integrity check, not a signature. Project
state is excluded from the manifest because it is meant to change.

Small projects do not need specifications: tasks can exist without one, and
an `engineering` spec needs only acceptance criteria. Use `hypothesis` specs
only for claims you intend to test.

## Agent compatibility

The core is files plus a CLI, so any agent that can run a shell command, or a
human who pastes a packet into a local model, can use it. Claude adapters are
generated and contain no independent policy; Codex and other runtimes read
AGENTS.md. Runtime discovery of skills and adapters is documented but not
verified on every product. Tool allowlists in adapters are not filesystem
sandboxes. Decisions with `needs_human` record the name given with `--by`;
the tool cannot authenticate it, so human gates rely on review of the Git
history and on the agent's instructions.
