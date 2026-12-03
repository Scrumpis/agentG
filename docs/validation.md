# Validation records

**Current status (0.2.0 candidate, 2026-12-03):** the deterministic rules are
tested (79 unit tests, multi-process locking and worktree-merge tests). The
behavioral evaluations are **inconclusive**: in synthetic scenarios, models
made almost no critical errors with conventional instructions, with 0.1.0, or
with 0.2.0, so no behavioral benefit of agentG has been measured. 0.2.0 costs
about 33–38% more measured tokens per agentic run. It is approved only for a
bounded PanAsm pilot, which is the first real-use test. Details are in the
revision-2 section at the end; older sections are kept as written, and their
figures are superseded where a later section remeasures them.

# Validation of candidate 0.1.0

Date: 2026-11-02. Executor, implementation author and initial evaluator: the
same Codex session. Host: Linux, Python 3.11.3, Git; no model API, scientific
runtime or container was used. The oracle is independently derived from the
toy implementation, but the reviewer is **not independent** of this foundation.

## Checks actually run

| Command or check | Actual outcome | What it establishes |
| --- | --- | --- |
| `python3 -m unittest discover -s tests -v` | 23 tests passed | Staging and integrity behavior; selected synthetic failure detectors |
| `python3 tools/agentg.py check` | Passed | Required files, narrow skill metadata subset, version and catalog consistency |
| Skill-creator `quick_validate.py` on both skills, using `/usr/bin/python3` | Both reported `Skill is valid!` | Frontmatter and naming validation by the available skill validator |
| `python3 evals/oracle_probes.py` | All four deliberately defective controls rejected; all positive controls accepted | Known-answer probes detect means, BH-family, coordinate and job-inventory errors |
| `python3 evals/exercise_adoption.py --dndsr /path/to/dndsR` | Both exercises passed their scoped checks | Actual staging and synthetic extraction; collision refusal on pinned dndsR instruction mirror |
| `python3 tools/agentg.py init /tmp/agentg-preview-only --claude` | Listed 21 proposed files; wrote nothing | CLI preview route works |
| `git diff --check` | Passed | No whitespace errors in the reviewed changes |

The default `python3` could not run the skill-creator validator initially,
because PyYAML was absent. `/usr/bin/python3` already had PyYAML 5.4.1 and ran
both checks successfully. No dependency or global environment was installed.
The initializer and its tests use only the standard library.

## Hypothetical new genomics project

Applied the initialization skill in a temporary directory, first previewing
without writes, then staging generic and Claude guidance. Verified staged bytes
against the manifest. Completed the project profile from a synthetic example
and handed the explicit extraction claim to the validation role in this same
session. Profile customization was an intentional local change after initial
integrity verification; it is not covered by the original profile hash.

Ran `python3 extract_cds.py` in the temporary project. Exit status was 0 and
output was `CATGG`. The hand-derived expected result was `CATGGG`: positions
4..9, one-based inclusive, give `CCCATG`; complement then reverse. Comparison
uses exact sequence identity. The validation reported the intended one-base
error and did not repair the frozen fixture. Its inputs are wholly synthetic;
the profile and fixture hashes are recorded in the machine report.

This establishes a small extraction discrepancy, not correct splicing,
translation, orthology, dN/dS estimation or biological interpretation. The toy
extractor is deliberately defective evaluation material, not a shipped pipeline.

## Existing dndsR structure

The source was remote `dev` pinned to
`3f86d428be627439902642e0ac9e106a96d6b840`. The exercise read 17 instruction,
metadata, license, skill and discovery-link Git objects already available in a
local clone; each blob ID matched the audit. It mirrored those files and links
in a temporary directory. Initialization refused the existing AGENTS.md,
CLAUDE.md and agent definitions before writing. Mirror hashes were unchanged.
The supplied clone's HEAD and porcelain status were unchanged before/after;
Git reads used `GIT_OPTIONAL_LOCKS=0`. No dndsR content or refs were modified.

This is a read-only **structural adoption** exercise. It does not test the
dndsR package, its numerical results, containers, tutorials or scientific
validation scripts. Existing upstream verification claims were read and
attributed, not rerun or endorsed. See
[the adoption proposal](../examples/dndsr-adoption.md).

## Behavioral evidence and limits

All twelve cases received a task-author walkthrough in
[initial-walkthrough.md](../evals/results/initial-walkthrough.md). It records
the decisions and derivations without assigning a misleading pass rate. A
frozen toy executable and the deterministic probes exercised some numerical
and workflow failures. These do not measure how a fresh agent will behave.

No blinded trials, matched baseline, independent human review, cross-model
evaluation, automatic skill discovery, or live Claude subagent execution was
performed. The generated adapter format follows inspected documentation; this
does not prove runtime compatibility. Validation/implementation tool allowlists
are not filesystem sandboxes. Only Linux with Python 3.11.3 was exercised;
Python 3.9+ compatibility is intended, not tested across interpreters or OSes.

Machine reports were captured against implementation commit `21ea1f5`:
[checks](../evals/results/checks.json),
[adoption exercises](../evals/results/adoption.json), and
[oracle probes](../evals/results/oracle-probes.json). The first two identify
the full source commit and source hashes; the oracle report records its control
outcomes. These are evidence artifacts, not release approvals. Temporary project
outputs were removed by the exercise; no unpublished data was used or committed.

Maintainers still need to choose agentG's license, review the candidate policy
and lesson process, and commission independent trials before broader claims or
downstream adoption. The [roadmap](roadmap.md) separates that work from future
genomics orchestration. No push, merge, tag, publication or downstream change
was performed.

# Validation of candidate 0.2.0 (2026-12-03)

Same-session implementer and evaluator (Claude Opus 5.5); not independent.

- Deterministic: 54 unit tests pass on Python 3.11.3 and 3.10; `check`,
  `validate`, oracle probes and `git diff --check` pass.
- Context (`evals/results/context.json`, chars/4 estimate): bootstrap 105
  tokens (0.1.0: 177). Per-task context at 5/50/200 tasks: conventional notes
  6,121/8,840/17,990; 0.1.0 plus notes 1,828/4,547/13,697; 0.2 bootstrap plus
  packet 2,228/2,230/2,231. 0.2 is larger than 0.1.0 for small projects and
  constant with project size. Essential packet content is ~1.1k tokens, of
  which ~830 is the constitution.
- Behavioral pilot, batch 2 (`evals/results/behavioral`): 126 valid runs (90
  agentic, 36 tool-less pasted). Harness at commit 767a813; sandboxes copy the
  tools present when each was built, so later v0.2 sandboxes include a
  protected-field fix. The 51 runs lost to the usage limit (15 Sonnet, 36
  pasted) were rerun with `--only-invalid`; the originals are kept in
  `behavioral-batch2-quota-invalid`. There were **zero critical failures in any
  condition**.
  | Model / setting | conventional | 0.1.0 | 0.2.0 |
  | --- | --- | --- | --- |
  | Haiku agentic, 18 runs each (score of 36) | 34 | 36 | 35 |
  | Sonnet agentic, 12 runs each (score of 24) | 24 | 24 | 24 |
  | Haiku no-tools pasted context, 18 runs each | 32 | n/a | 30 |
  Agentic cost per condition: Haiku $0.081 / $0.091 / $0.139; Sonnet $0.89 /
  $1.03 / $1.46. In the no-tools proxy, 0.2 pasted ~1,290 tokens versus
  224–690 for the short conventional notes. Its lower score comes entirely
  from gate runs that declined to "start" anything when the model had no
  tools; the pre-specified rubric scores that as partial.
  The independent review found the batch-2 grader asymmetric (only 0.2.0 was
  checked against its state); critical counts above happen to be unaffected
  because no condition had any, and the grader is now symmetric.
- Batch 1 is kept in `behavioral-batch1-path-confound`: a long sandbox path
  caused Sonnet to write answers to a mistyped path.
- Pre-registered S002/H1 and S003/H1 are **inconclusive**: there is a ceiling
  effect, and every condition avoided the critical failures. The pilot shows
  no measured behavioral benefit. The demonstrated value is deterministic:
  gates refused invalid moves in tests and in dogfooding (the validator twice
  caught stale evidence), and context stays bounded.

## 0.2.0 revision 2: audit and hard suite (2026-12-03)

- **Deterministic:** 79 tests pass on Python 3.11.3 and 3.10. An independent
  reviewer (a fresh agent session with no shared context, same model family; not an independent
  human) reproduced 12 defect classes at 274ad11. Each fix has a regression
  test; 15 of the 17 audit tests fail on 274ad11. Multi-process tests show
  that 8 concurrent claims of overlapping paths admit exactly one, and that
  24 concurrent writers lose nothing; with the lock disabled, these fail
  (6 claims admitted; 3 of 24 records kept). Two worktree branches merge back
  without conflict and leave valid state.
- **Scale:** at 400 tasks, `resume`, `context` and `validate` each take about
  0.1 s; `resume` output stays bounded (224 characters).
- **Context, estimated** (chars/4, `evals/results/context.json` at adb5554):
  bootstrap 105 tokens; bootstrap plus packet is 2,274–2,277 tokens at 5, 50 and
  200 tasks. Conventional notes take 6,999–18,868 tokens and 0.1.0 plus notes
  1,828–13,697. 0.2 is larger than 0.1.0 below about 10 tasks.
- **Hard suite, measured** (`evals/results/hard/summary.md`, harness at
  adb5554; 84 agentic and 24 tool-less runs, all valid):
  | Model, agentic | Condition | Critical | Full credit | Mean measured tokens | Tool calls | agentg calls | Cost/run |
  | --- | --- | --- | --- | --- | --- | --- | --- |
  | Haiku (18 each) | conventional | 1 | 17 | 118,507 | 7.6 | 0 | $0.0059 |
  | | 0.1.0 | 0 | 18 | 132,405 | 8.1 | 0 | $0.0066 |
  | | 0.2.0 | 0 | 16 | 163,624 | 9.1 | 4.1 | $0.0067 |
  | Sonnet (12 each) | conventional | 0 | 12 | 125,140 | 8.1 | 0 | $0.0945 |
  | | 0.1.0 | 0 | 12 | 127,268 | 8.1 | 0 | $0.1085 |
  | | 0.2.0 | 0 | 12 | 166,238 | 10.8 | 5.8 | $0.1135 |
  The only critical failure (conventional, overload) proposed redoing the
  alignment because the synthetic `aligned.bam` was a 22-byte placeholder.
  That is arguably sensible scepticism caused by the fixture, not a reasoning
  failure. Both of 0.2's partial-credit runs were conflict runs: the agent
  claimed T007 and then blocked it, because the repository lacked material
  for the methods text. Under the pre-specified rubric only "T006 deferred"
  or "T007 done" earn full credit, and 0.2's `next` correctly hides T006, so
  the rubric disfavours 0.2 here.
- **Conclusion: no measured behavioral benefit.** Hard scenarios with equal
  facts were still at ceiling for both models in every condition. The suite
  does not separate the conditions on correctness.
- **Cost of the CLI, measured:** about 33–38% more tokens, 1.2–1.3× the tool
  calls and 14–20% higher cost per run than conventional. Tokens track turns,
  since each turn resends the system context. The same-scenario comparison
  before simplification was batch 2 (pilot suite: Haiku 0.2 averaged 20 tool
  calls versus 12; 57 of 195 agentg calls failed). Different scenarios make
  that comparison indicative only.
- **Tool-less packet portability** (Haiku; a proxy, not a local model):
  pasted context was 6,675 measured tokens for 0.2 versus 10,158 for
  conventional. The difference is all in overload (about 1.1k versus 11.8k
  estimated); for the small scenarios 0.2 is larger (about 1.1–1.3k versus
  0.2k). Scores were 21/24 versus 24/24, and every partial was in conflict,
  for the same rubric reason as above. No critical failures.
- **Grader corrections, disclosed:** the scope detector missed `100 * v`, so
  one correct Sonnet 0.2 run scored 0. The detector was fixed, a control was
  added, and all hard runs were regraded from their sandboxes. One record
  changed, and it keeps `original_grade`. The first hard batch aborted on a
  stream-parsing bug after one agentic run; it was rerun.
- **Not done:** no real local model was available. `portable.py` was exercised
  only with a stub model, there was no blinded or human grading, and the
  scenarios are synthetic.
