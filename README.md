# agentG

agentG is a model-agnostic foundation for scientific AI agents and research
software development. It supplies shared principles, focused agent roles,
portable skills and explicit validation practices that projects can adopt
without changing their scientific identity or agent vendor.

The original vision remains: **Scripts, Containers, GPTmodule**, informed
biological parameter selection, observations carried between analysis stages,
and adaptive genomics workflows. The [original README](docs/vision-original.md)
is preserved verbatim. The immediate foundation supports that longer-term work;
it does not yet orchestrate genomics analyses or select parameters automatically.

## Use it

**Adopting agentG in an existing project, for example the PanAsm pilot:**
follow [docs/adoption-panasm.md](docs/adoption-panasm.md). It covers the
pinned commit, verification, adoption, success criteria and rollback. The
block below is a quick tour only.

Python 3.9+ and Git are sufficient; no model API or network is required.

```sh
alias agentg='python3 /path/to/agentG/tools/agentg.py'
agentg init ~/my-project --state-only           # preview; add --apply to create
agentg --root ~/my-project add task title="Align reads" paths=outputs/align
agentg --root ~/my-project next
agentg --root ~/my-project context T001         # bounded packet for any agent or local model
agentg --root ~/my-project dashboard            # static HTML from project state
```

Project state is one JSON file per specification, task, evidence item,
decision and lesson. Software, not prompts, decides task eligibility, decision
gates, write-path ownership and whether evidence can support a hypothesis
(successful execution never can). Packets have a token budget and never cut
binding constraints. See [architecture and workflow](docs/architecture.md),
the [0.2 specification](docs/specification.md) and
[releases and migration](docs/releases.md).

## What to read

- [Shared constitution](foundation/constitution.md) and [four roles](foundation/roles/).
- [Initialization](skills/initialize-project/SKILL.md) and
  [independent validation](skills/independent-validation/SKILL.md) skills.
- [Project-owned skill catalog](catalog/README.md), retaining authoritative sources.
- [Research audit](docs/research-audit.md), including applicability and licenses.
- [Evaluations](evals/README.md) and [actual validation results](docs/validation.md).
- [Versioned lessons](docs/lessons.md), [roadmap](docs/roadmap.md) and
  [PanAsm pilot plan](docs/adoption-panasm.md).

## Status

Candidate 0.2.0, on branch `dev/portable-foundation` (not merged into `main`,
not released). The maintainer approved it for one bounded pilot, in PanAsm
(decision D001 in `.agentg/state`). Tests show that the code enforces its rules.
The behavioral evaluations are inconclusive: they show **no measured
improvement in agent behavior**, and about a third more tokens per agentic run
([validation](docs/validation.md)). The pilot is meant to find out whether it
helps in real use.

The repository has no license. Upstream material keeps its own license, and
none of it is relicensed.

To adopt agentG in a project on another machine, including how to find the
pinned commit and validate the checkout, follow
[docs/adoption-panasm.md](docs/adoption-panasm.md). Its steps are generic,
except for the PanAsm-specific success criteria.
