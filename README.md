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

Candidate version 0.2.0 is under active development. Tests and a small
behavioral pilot do not prove agent behavior or scientific validity in
general. agentG's license and maintainer approval remain open decisions; no
upstream material is silently relicensed.
