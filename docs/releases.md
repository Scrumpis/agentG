# Releases, migration and rollback

Versions are review conventions; none of these is tagged or published.

## 0.2.0 candidate, revision 2 (2026-12-03)

Fixes from an independent review and audit (each has a regression test that
fails on the earlier candidate): state changes are locked per checkout;
worktree claims are committed before branching and rolled back on failure;
IDs created in linked worktrees carry a suffix and the log merges by union;
corrections cannot launder pre-freeze evidence; `conclude` rejects superseded
or contradicted evidence and needs `--revise` to replace a conclusion; stale
artifacts propagate to conclusions, dependents and packets; packets are
measured against the budget with strict tier priority and an essential,
capped handoff; decided decisions stay in the packets of tasks they govern;
tasks whose write paths overlap an active claim are not eligible.

Added: `amend` with recorded reasons and re-freezing; optional `humans` list
for `needs_human` decisions; tamper evidence for unlogged protected changes;
`done --evidence` in one step; default owner (`AGENTG_OWNER`); evidence that
defaults to `execution` and inherits spec and hypothesis from its task.

Simplified: `after_freeze` and stored `superseded_by` are replaced by
timestamps and a link derived on load (older records stay valid).

Migration from revision 1: none required. `.agentg/state/.gitignore` and
`.gitattributes` are created for new state; add them by hand to existing
state (`.lock`, `*.tmp`; `log.jsonl merge=union`).

## 0.2.0 candidate (2026-12-03)

Added: project state under `.agentg/state/` (specs, tasks, evidence,
decisions, lessons, transition log); deterministic eligibility, decision gates,
write-path ownership and claim rules; bounded task packets; static dashboard
and cross-project overview; `init --state-only`; lesson promotion gate in
`check`; context measurement and a behavioral pilot harness.

Changed: generated AGENTS.md is a 5-line bootstrap pointing to `agentg resume`
and `agentg context`; full `init --apply` also creates `project.json`. The
constitution text is unchanged apart from its version line. Roles and skills
are unchanged in meaning.

### Migration from 0.1.0

Nothing breaks. A 0.1.0 project keeps working with its staged files. To use
state, run `agentg init . --state-only` (preview), then with `--apply`, and
add one line to your existing AGENTS.md pointing to `agentg resume`. Session
notes can stay; move open items into tasks as you touch them rather than in
bulk. Restaging the full bundle is optional; the manifest will record 0.2.0.

### Rollback

State files are additive: delete `.agentg/state/` and the generated
`.agentg/build/` (or `git revert` the commit that added them) to return to 0.1.0 behavior. Framework rollback is checking out
the prior reviewed agentG commit (`ca16329` for 0.1.0); project state written by
0.2.0 is plain JSON and remains readable without the tool.

## 0.1.0 candidate (2026-11-02)

Constitution, four roles, two skills, offline staging with manifest hashes,
evaluation cases and oracle probes. See [validation.md](validation.md).
