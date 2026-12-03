# agentG development

Run `python3 tools/agentg.py resume`, then `python3 tools/agentg.py context TASK`
for a bounded packet (constraints, constitution, role). Change project state only
through the CLI. Design: [docs/specification.md](docs/specification.md) and
[docs/architecture.md](docs/architecture.md).

Preserve `docs/vision-original.md`. Use a development branch. Local commits are
allowed; do not push, merge, tag, publish, relicense or modify another
repository without explicit authorization.

Checks: `python3 -m unittest discover -s tests -v` and
`python3 tools/agentg.py check`. Skills live in `skills/`; the upstream catalog
is `catalog/skills.json`. Vendor adapters are generated, never policy sources.
