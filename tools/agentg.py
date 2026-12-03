#!/usr/bin/env python3
"""agentG CLI: foundation staging, project state, packets, dashboard. Python 3.9+, stdlib only."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agentg_dashboard as dashboard  # noqa: E402
import agentg_state as state  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
ROLES = ("scientific-auditor", "software-auditor", "validation-engineer",
         "implementation-agent")
SKILLS = ("initialize-project", "independent-validation")
BOOTSTRAP = """# Project guidance (agentG)

Run `agentg resume`, then `agentg context TASK` for a bounded task packet with
binding constraints, constitution and role (`agentg` = python3 AGENTG/tools/agentg.py).
Change state only through `agentg`; dashboards and summaries are generated.
Without project state, read .agentg/constitution.md and .agentg/project.md.
Existing project instructions and task authorization take precedence.
"""


def digest(data):
    return hashlib.sha256(data).hexdigest()


def revision():
    result = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"],
                            capture_output=True, text=True, check=True)
    return result.stdout.strip()


def payload(claude=False):
    """Generate adapters from canonical text; never execute project code."""
    files = {}
    sources = {}
    mapping = {"VERSION": ".agentg/VERSION",
               "foundation/constitution.md": ".agentg/constitution.md",
               "foundation/project-template.md": ".agentg/project.md",
               "docs/third-party/dndsR-LICENSE.md": ".agentg/third-party/dndsR-LICENSE.md"}
    mapping.update({f"foundation/roles/{n}.md": f".agentg/roles/{n}.md" for n in ROLES})
    mapping.update({f"skills/{n}/SKILL.md": f".agentg/skills/{n}/SKILL.md" for n in SKILLS})
    for source, target in mapping.items():
        data = (ROOT / source).read_bytes()
        files[target] = data
        sources[source] = digest(data)
    files["AGENTS.md"] = BOOTSTRAP.encode()
    for name in SKILLS:
        files[f".agents/skills/{name}/SKILL.md"] = files[f".agentg/skills/{name}/SKILL.md"]
    if claude:
        files["CLAUDE.md"] = b"@AGENTS.md\n"
        for name in ROLES:
            inspect_only = name in ROLES[:2]
            tools = "Read, Grep, Glob" if inspect_only else "Read, Grep, Glob, Bash, Edit, Write"
            description = f"Use for a requested {name.replace('-', ' ')} task within its authorized scope."
            body = files[".agentg/constitution.md"] + b"\n" + files[f".agentg/roles/{name}.md"]
            files[f".claude/agents/{name}.md"] = (
                f"---\nname: {name}\ndescription: {description}\ntools: {tools}\n---\n\n"
                "<!-- Generated from agentG canonical files; regenerate rather than edit. -->\n\n"
                "Read `.agentg/project.md` for project-specific constraints.\n\n"
            ).encode() + body
        for name in SKILLS:
            files[f".claude/skills/{name}/SKILL.md"] = files[f".agentg/skills/{name}/SKILL.md"]
    manifest = {
        "format_version": 1,
        "foundation_version": (ROOT / "VERSION").read_text().strip(),
        "source_repository": "https://github.com/Scrumpis/agentG",
        "source_commit": revision(),
        "source_files_sha256": sources,
        "files_sha256": {name: digest(data) for name, data in sorted(files.items())},
        "note": "Hashes identify exact bytes, including any local source edits. Not a signature or approval.",
    }
    files[".agentg/manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    return files


def conflicts(target, files):
    """Preflight the entire addition set, including symlinks and parent files."""
    problems = set()
    for name in ("AGENTS.md", "CLAUDE.md", "GEMINI.md", ".github/copilot-instructions.md",
                 ".claude/rules", ".claude/agents", ".cursor/rules"):
        path = target / name
        if path.exists() or path.is_symlink():
            problems.add(f"existing project guidance: {name}; stage elsewhere")
    # Check lexical ancestors before resolving: do not adopt through a symlink.
    for parent in (target, *target.parents):
        if parent.is_symlink():
            problems.add(f"symlink ancestor: {parent}")
        elif parent.exists() and not parent.is_dir():
            problems.add(f"not a directory: {parent}")
    if (target / ".agentg").exists() or (target / ".agentg").is_symlink():
        problems.add("existing .agentg bundle; stage elsewhere and reconcile manually")
    for name in files:
        path = target / name
        if path.exists() or path.is_symlink():
            problems.add(f"existing path: {name}")
        for parent in path.parents:
            if parent == target:
                break
            if parent.is_symlink() or (parent.exists() and not parent.is_dir()):
                problems.add(f"unsafe parent: {parent}")
    return sorted(problems)


def initialize(target, apply=False, claude=False):
    target = Path(target).absolute()
    if ".." in target.parts:
        raise ValueError("Use a target path without '..' components")
    files = payload(claude)
    problems = conflicts(target, files)
    if problems:
        raise ValueError("Refusing initialization:\n" + "\n".join(problems))
    print(f"{'Adding' if apply else 'Plan only; would add'} {len(files)} files to {target}")
    for name, data in sorted(files.items()):
        print(name)
        if apply:
            path = target / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as handle:
                handle.write(data)
    print(".agentg/state/project.json (project state, excluded from manifest)")
    if apply:
        state.init_state(target, target.name, apply=True)
    else:
        print("No files written. Use --apply within your authorized scope to stage this plan.")


def verify(target):
    """Detect accidental bundle drift; this is not an adversarial verifier."""
    target = Path(target)
    manifest = json.loads((target / ".agentg/manifest.json").read_text())
    if manifest["format_version"] != 1:
        raise ValueError("Unsupported manifest format")
    failures = []
    for name, expected in manifest["files_sha256"].items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError(f"Unsafe manifest path: {name}")
        path = target / relative
        if not path.is_file() or path.is_symlink() or digest(path.read_bytes()) != expected:
            failures.append(name)
    if failures:
        raise ValueError("Changed or missing bundle files:\n" + "\n".join(failures))
    print(f"Bundle hashes match {manifest['foundation_version']}; this is an integrity check only.")


def check():
    """Check the narrow metadata subset used here, not arbitrary YAML."""
    version = (ROOT / "VERSION").read_text().strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError("VERSION must contain major.minor.patch")
    if f"Foundation version: {version}." not in (ROOT / "foundation/constitution.md").read_text():
        raise ValueError("Constitution version differs from VERSION")
    for name in ROLES:
        if not (ROOT / f"foundation/roles/{name}.md").is_file():
            raise ValueError(f"Missing role: {name}")
    for name in SKILLS:
        data = (ROOT / f"skills/{name}/SKILL.md").read_text()
        if not data.startswith("---\n") or "\n---\n" not in data[4:]:
            raise ValueError(f"Missing skill frontmatter: {name}")
        header, body = data[4:].split("\n---\n", 1)
        metadata = dict(line.split(": ", 1) for line in header.splitlines())
        if metadata.get("name") != name or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
            raise ValueError(f"Invalid skill name: {name}")
        if len(name) > 64 or not 1 <= len(metadata.get("description", "")) <= 1024:
            raise ValueError(f"Invalid skill metadata: {name}")
        if not body.strip() or len(data.splitlines()) > 100:
            raise ValueError(f"Missing or excessive skill instructions: {name}")
    catalog = json.loads((ROOT / "catalog/skills.json").read_text())
    ids = set()
    for entry in catalog["skills"]:
        if entry["id"] in ids:
            raise ValueError("Duplicate skill catalog ID")
        ids.add(entry["id"])
        if not re.fullmatch(r"[0-9a-f]{40}", entry["reviewed_commit"]):
            raise ValueError(f"Catalog revision must be immutable: {entry['id']}")
        if not entry["source_repository"].startswith("https://github.com/"):
            raise ValueError("Catalog requires an authoritative repository URL")
        if not entry["source_path"].endswith("/SKILL.md") or not entry["verification_path"]:
            raise ValueError("Catalog requires skill and verification locations")
    check_lessons(ROOT / "lessons")
    print("Foundation metadata, catalog and lesson checks passed; no behavior or scientific claims verified.")


LESSON_STATES = ("proposed", "accepted", "narrowed", "rejected", "superseded", "withdrawn")


def check_lessons(folder):
    """Promotion gate: an accepted lesson needs a baseline comparison and an approver."""
    seen = set()
    for path in sorted(folder.glob("*.md")):
        number = path.name[:4]
        if not re.fullmatch(r"\d{4}", number) or number in seen:
            raise ValueError(f"Lesson files need a unique 4-digit prefix: {path.name}")
        seen.add(number)
        fields = dict(re.findall(r"^- ([A-Za-z /]+): (.+)$", path.read_text(), re.M))
        status = fields.get("Status", "").split(";")[0].strip()
        if status not in LESSON_STATES:
            raise ValueError(f"{path.name}: Status must start with one of {LESSON_STATES}")
        if status == "accepted":
            for field in ("Baseline comparison", "Approval"):
                value = fields.get(field, "none").strip().lower()
                if value.startswith(("none", "todo", "pending")):
                    raise ValueError(f"{path.name}: accepted lesson needs {field}")
            evidence = re.findall(r"evals/results/\S+", fields["Baseline comparison"])
            if not evidence or not all((ROOT / e.rstrip(".,;)")).exists() for e in evidence):
                raise ValueError(f"{path.name}: Baseline comparison must cite existing evals/results files")


def _project(args):
    return state.Project(state.find_root(args.root))


def _pairs(values):
    fields = {}
    for item in values:
        if "=" not in item:
            raise ValueError(f"Expected key=value, got: {item}")
        key, value = item.split("=", 1)
        fields[key.strip()] = value
    return fields


def _show(record):
    print(json.dumps(record, indent=2, sort_keys=True))


def run_state_command(args):
    if args.command == "init" and args.state_only:
        path, meta = state.init_state(args.target, args.name, args.apply)
        verb = "Created" if args.apply else "Plan only; would create"
        print(f"{verb} {path}\n" + json.dumps(meta, indent=2))
        print("\nOptional, after review: add to your existing AGENTS.md (do not replace it):\n"
              "  Project state: run `agentg resume`, then `agentg context TASK` for a task packet.")
        return
    root = state.find_root(args.root)
    if args.command in MUTATING:
        with state.locked(root) as project:
            return _dispatch(args, project)
    return _dispatch(args, state.Project(root))


MUTATING = {"add", "freeze", "amend", "claim", "done", "fail", "block", "release", "unblock",
            "cancel", "retry", "handoff", "conclude", "decide"}


def _commit_state(root, message):
    """Commit only .agentg/state so a worktree branch starts from the claim."""
    git = ["git", "-C", str(root)]
    subprocess.run(git + ["add", "--", ".agentg/state"], check=True, capture_output=True)
    subprocess.run(git + ["commit", "-q", "-m", message, "--", ".agentg/state"], check=True,
                   capture_output=True)


def _dispatch(args, project):
    actor = getattr(args, "actor", None)
    cmd = args.command
    if cmd == "add":
        _show(project.add(args.kind, _pairs(args.fields), actor))
    elif cmd == "show":
        matches = [k for k in state.KINDS if args.id in project.records[k]]
        if not matches:
            raise ValueError(f"No record {args.id}")
        for kind in matches:
            _show(project.get(kind, args.id))
    elif cmd == "freeze":
        _show(project.freeze(args.spec, actor))
    elif cmd == "amend":
        _show(project.amend(args.spec, _pairs(args.fields), args.reason, actor))
    elif cmd == "next":
        for task in project.eligible():
            print(f"{task['id']}  {task['title']}  role={task.get('role', '-')}  "
                  f"paths={','.join(task.get('paths', [])) or '-'}")
    elif cmd == "claim":
        owner = args.owner or os.environ.get("AGENTG_OWNER") or "agent"
        if args.worktree:
            state.worktree_preflight(project, args.task)
        task = project.transition(args.task, "claimed", actor or owner, owner=owner)
        if args.worktree:
            try:
                _commit_state(project.root, f"agentg: claim {args.task} for {owner}")
                path = state.worktree(project, args.task)
            except subprocess.CalledProcessError:
                project.transition(args.task, "todo", owner)  # do not strand the claim
                raise
            print(f"Worktree: {path} (branch agentg/{args.task}). Work and record state there; "
                  "merge the branch back when done.")
        _show(task)
    elif cmd in ("done", "fail", "block", "release", "unblock", "cancel", "retry"):
        target = {"done": "done", "fail": "failed", "block": "blocked", "release": "todo",
                  "unblock": "todo", "cancel": "cancelled", "retry": "todo"}[cmd]
        extra = {"reason": args.reason} if args.reason else {}
        caller = os.environ.get("AGENTG_OWNER")
        current = project.get("task", args.task)
        if caller and current["status"] == "claimed" and current.get("owner") not in (None, caller):
            raise ValueError(f"{args.task} is claimed by {current['owner']}, not {caller}")
        if cmd == "done" and args.evidence:
            fields = {"task": args.task, "summary": args.evidence, "level": args.level,
                      "outcome": args.outcome, "artifacts": args.artifacts}
            print(f"Recorded {project.add('evidence', fields, actor)['id']}")
        _show(project.transition(args.task, target, actor, **extra))
    elif cmd == "handoff":
        task = project.get("task", args.task)
        task["handoff"] = " ".join(args.text)
        task["handoff_time"] = state.now()
        project.save("task", task, "handoff", actor)
        print(f"Handoff recorded for {args.task}; previous handoffs remain in log.jsonl only.")
    elif cmd == "conclude":
        _show(project.conclude(args.spec, args.hypothesis, args.status, args.evidence, actor,
                               revise=args.revise))
    elif cmd == "decide":
        _show(project.decide(args.decision, args.choice, args.by, args.rationale or ""))
    elif cmd == "status":
        print(json.dumps(project.summary(), indent=2))
    elif cmd == "resume":
        summary = project.summary()
        print(f"Project {summary['project']}: tasks {summary['tasks']}")
        mine = [t for t in project.records["task"].values() if t["status"] == "claimed"
                and (not args.owner or t.get("owner") == args.owner)]
        for task in mine:
            print(f"IN PROGRESS {task['id']} ({task.get('owner')}): {task['title']}\n"
                  f"  handoff: {task.get('handoff', 'none')}\n  next: agentg context {task['id']}")
        if summary["human_decisions"]:
            print("Waiting for human decisions: " + ", ".join(summary["human_decisions"]))
        eligible = summary["eligible"]
        shown = ", ".join(eligible[:10]) + (f" (+{len(eligible) - 10} more: agentg next)"
                                             if len(eligible) > 10 else "")
        print("Eligible to start: " + (shown or "none"))
        problems = project.validate()
        print("State validation: " + ("ok" if not problems else f"{len(problems)} issue(s); run validate"))
    elif cmd == "context":
        text, stats = state.build_packet(project, args.task, args.budget)
        if args.stats:
            print(json.dumps(stats, indent=2))
        else:
            print(text)
    elif cmd == "validate":
        problems = project.validate()
        for problem in problems:
            print(problem)
        if problems:
            raise ValueError(f"{len(problems)} state problem(s)")
        print("State valid: references, dependencies, transitions, claims and artifact hashes.")
    elif cmd == "dashboard":
        out = Path(args.out) if args.out else project.root / ".agentg/build/dashboard.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        if args.overview:
            rows = []
            for index, other in enumerate([project.root] + [Path(p) for p in args.overview]):
                proj = state.Project(state.find_root(other))
                # Pages go next to the overview; other projects are only read.
                link = out.parent / "projects" / f"{index:02d}-{proj.root.name}.html"
                link.parent.mkdir(parents=True, exist_ok=True)
                link.write_text(dashboard.render(proj, proj.validate(), link.parent))
                rows.append((proj.meta.get("name", proj.root.name),
                             os.path.relpath(link, out.parent), proj.summary(), len(proj.validate())))
            out.write_text(dashboard.render_overview(rows))
        else:
            out.write_text(dashboard.render(project, project.validate(), out.parent))
        print(f"Wrote {out}")
    elif cmd == "lessons":
        lessons = list(project.records["lesson"].values())
        if args.export:
            ready = [l for l in lessons if l["scope"] == "general" and not l.get("private", True)]
            held = len([l for l in lessons if l["scope"] == "general"]) - len(ready)
            for l in ready:
                print(f"# Proposed lesson from {project.meta.get('name')} {l['id']}\n\n"
                      f"- Status: proposed\n- Kind: {l['kind']}\n- Observation: {l['text']}\n"
                      f"- Evidence: {l.get('evidence', 'not recorded')}\n- Proposed rule: TODO\n"
                      "- Counterexample: TODO\n- Baseline comparison: TODO\n- Approval: none\n")
            print(f"{len(ready)} exportable; {held} general lesson(s) held back as private. "
                  "Nothing was written to the framework repository.", file=sys.stderr)
        else:
            for l in lessons:
                print(f"{l['id']} [{l['kind']}, {l['scope']}{', private' if l.get('private') else ''}] {l['text']}")


def main():
    parser = argparse.ArgumentParser(description="agentG: portable scientific project state and guidance.")
    parser.add_argument("--root", default=".", help="project directory (searched upward)")
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init", help="preview or stage additions; never overwrite")
    init.add_argument("target")
    init.add_argument("--apply", action="store_true")
    init.add_argument("--claude", action="store_true")
    init.add_argument("--state-only", action="store_true",
                      help="only add .agentg/state/project.json (safe for existing projects)")
    init.add_argument("--name")
    integrity = sub.add_parser("verify", help="check an initialized bundle against its manifest")
    integrity.add_argument("target")
    sub.add_parser("check", help="validate foundation metadata, catalog and lessons offline")
    add = sub.add_parser("add", help="add spec|task|evidence|decision|lesson from key=value pairs")
    add.add_argument("kind", choices=sorted(state.KINDS))
    add.add_argument("fields", nargs="*")
    add.add_argument("--actor")
    show = sub.add_parser("show", help="print one record")
    show.add_argument("id")
    freeze = sub.add_parser("freeze", help="fix a spec's criteria before testing")
    freeze.add_argument("spec")
    freeze.add_argument("--actor")
    amend = sub.add_parser("amend", help="change a spec with a reason; re-freezes changed criteria")
    amend.add_argument("spec")
    amend.add_argument("fields", nargs="+")
    amend.add_argument("--reason", required=True)
    amend.add_argument("--actor")
    sub.add_parser("next", help="list tasks eligible to start")
    claim = sub.add_parser("claim", help="take ownership of an eligible task")
    claim.add_argument("task")
    claim.add_argument("--owner", help="defaults to $AGENTG_OWNER or 'agent'")
    claim.add_argument("--worktree", action="store_true", help="create Git worktree agentg/TASK")
    claim.add_argument("--actor")
    for name in ("done", "fail", "block", "release", "unblock", "cancel", "retry"):
        p = sub.add_parser(name, help=f"task transition: {name}")
        p.add_argument("task")
        p.add_argument("--reason")
        p.add_argument("--actor")
        if name == "done":
            p.add_argument("--evidence", help="record evidence with this summary, then finish")
            p.add_argument("--level", choices=state.LEVELS, default="execution")
            p.add_argument("--outcome", choices=state.OUTCOMES)
            p.add_argument("--artifacts", help="comma-separated output paths to hash")
    handoff = sub.add_parser("handoff", help="replace a task's handoff note (bounded)")
    handoff.add_argument("task")
    handoff.add_argument("text", nargs="+")
    handoff.add_argument("--actor")
    conclude = sub.add_parser("conclude", help="record a hypothesis outcome from evidence")
    conclude.add_argument("spec")
    conclude.add_argument("hypothesis")
    conclude.add_argument("status", choices=state.HYPOTHESIS_STATES[1:])
    conclude.add_argument("--evidence", nargs="+", default=[])
    conclude.add_argument("--actor")
    conclude.add_argument("--revise", action="store_true", help="replace an earlier conclusion")
    decide = sub.add_parser("decide", help="record a decision (humans for needs_human)")
    decide.add_argument("decision")
    decide.add_argument("--choice", required=True)
    decide.add_argument("--by", required=True)
    decide.add_argument("--rationale")
    sub.add_parser("status", help="machine-readable summary")
    resume = sub.add_parser("resume", help="recover after interruption or model switch")
    resume.add_argument("--owner")
    context = sub.add_parser("context", help="bounded task packet")
    context.add_argument("task")
    context.add_argument("--budget", type=int)
    context.add_argument("--stats", action="store_true")
    sub.add_parser("validate", help="check state integrity and scientific claim rules")
    dash = sub.add_parser("dashboard", help="write static HTML dashboard")
    dash.add_argument("--out")
    dash.add_argument("--overview", nargs="*", help="other project roots for a cross-project page")
    lessons = sub.add_parser("lessons", help="list project lessons or print exportable proposals")
    lessons.add_argument("--export", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "init" and not args.state_only:
            initialize(args.target, args.apply, args.claude)
        elif args.command == "verify":
            verify(args.target)
        elif args.command == "check":
            check()
        else:
            run_state_command(args)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
