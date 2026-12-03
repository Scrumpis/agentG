# Releases, migration and rollback

Versions are review conventions; none of these is tagged or published.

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

State files are additive: delete `.agentg/state/` (or `git revert` the commit
that added it) to return to 0.1.0 behavior. Framework rollback is checking out
the prior reviewed agentG commit (`ca16329` for 0.1.0); project state written by
0.2.0 is plain JSON and remains readable without the tool.

## 0.1.0 candidate (2026-11-02)

Constitution, four roles, two skills, offline staging with manifest hashes,
evaluation cases and oracle probes. See [validation.md](validation.md).
