# Roadmap and maintainer decisions

## Available in candidate 0.2.0

- 0.1.0 constitution, roles, skills, staging, manifests and evaluation cases.
- Project state with specifications, tasks, evidence, decisions and lessons;
  deterministic gates; bounded task packets; static dashboard and overview.
- Lesson promotion gate, release/migration/rollback notes.
- Context measurement and a small, recorded behavioral pilot.

This manages research work; it does not execute analyses or schedule jobs.

## Next: pilot before adding infrastructure

1. Maintainer decisions, then the bounded [PanAsm pilot](adoption-panasm.md)
   with its pre-set success criteria.
2. Run `evals/behavioral/portable.py` on at least one local open-weights model.
3. Behavioral scenarios drawn from real pilot incidents, replacing synthetic
   ones where possible; blinded grading by someone other than the author.
4. Only on demonstrated need: an updater for staged bundles, a task-edit
   command (dependencies and paths are hand-edited in JSON today), scheduler
   job references, RO-Crate/PROV export, cross-project lesson aggregation.

## Later: the original genomics orchestration vision

Retain the original **Scripts, Containers, GPTmodule** decomposition, with a
model-neutral decision layer in place of a required GPT dependency. Versioned
project skills should wrap established software; existing runners (for example
CWL) can execute bounded steps. Record parameter rationale, input provenance,
compute budget and interpretation uncertainty before adaptive execution.

Explore literature-supported parameter choice for ploidy, genome size and GC
context, and carrying observations between pipeline stages. Each decision needs
a testable biological justification and validation on suitable data. Do not
encode a general “high GC means change parameter X” rule without method-specific
evidence. An enrichment filter changed after viewing p-values is exploratory;
preserve all attempts, define stopping rules, and use confirmatory data or
sensitivity analysis before strong claims. The original idea of iterating
`dndsR::ipr_enrichment` is a research question, not an implemented optimizer.

Only then consider scheduling, checkpoint/resume, isolated execution,
literature retrieval, optional MCP transport and RO-Crate/PROV export. Training
or fine-tuning is an empirical option, not an initial dependency. Human review
and independent scientific validation remain necessary for consequential claims.

## Decisions for maintainers

1. Choose agentG's license before external distribution; the original repository
   has no license. Upstream licenses do not license agentG automatically.
2. Approve or revise the candidate constitution, role boundaries, lesson process,
   0.2 state rules and version (decision D001 in `.agentg/state`). These local commits do not constitute that approval.
3. Assign scientific/engineering reviewers and choose the next two trial
   projects, agent runtimes and resource budgets.
4. Decide which project-owned skills to catalog next and who maintains pins.
5. Authorize any downstream adoption, push, merge, release, tag or publication
   separately. None is performed by this task.
