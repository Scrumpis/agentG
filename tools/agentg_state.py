"""Authoritative project state, deterministic rules and context packets.

Python 3.9+, standard library only. One JSON file per record under
.agentg/state/; generated views (status, packets, dashboards) are never stored
as sources of truth.
"""

import contextlib
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time

FRAMEWORK = Path(__file__).resolve().parents[1]
KINDS = {"spec": "specs", "task": "tasks", "evidence": "evidence",
         "decision": "decisions", "lesson": "lessons"}
PREFIX = {"spec": "S", "task": "T", "evidence": "E", "decision": "D", "lesson": "L"}
SPEC_KINDS = ("hypothesis", "exploratory", "engineering")
TASK_STATES = ("todo", "claimed", "done", "failed", "blocked", "cancelled")
TRANSITIONS = {  # from -> allowed targets; enforced, not advisory
    "todo": {"claimed", "blocked", "cancelled"},
    "claimed": {"done", "failed", "todo", "blocked", "cancelled"},
    "blocked": {"todo", "cancelled"},
    "failed": {"todo", "cancelled"},
    "done": set(), "cancelled": set(),
}
LEVELS = ("execution", "regression", "analysis", "independent")
SUPPORTING_LEVELS = ("analysis", "independent")
OUTCOMES = ("supports", "refutes", "inconclusive", "n/a")
HYPOTHESIS_STATES = ("untested", "supported", "refuted", "inconclusive")
LIST_FIELDS = {"depends_on", "paths", "skills", "options", "blocks", "artifacts",
               "alternatives", "controls", "acceptance", "constraints"}
# Fields only commands may set; `add` refuses them so rules cannot be bypassed.
PROTECTED = {"created", "observed", "frozen", "owner", "completed_by", "superseded_by", "after_freeze",
             "sha256", "decision", "by", "decided", "concluded", "handoff_time", "updated"}
PROTECTED_STATUS = ("task", "decision", "evidence")
DEFAULT_BUDGET = 4000
STALE_LOCK_SECONDS = 120
HANDOFF_CHARS = 1200
AMENDABLE = ("title", "question", "hypotheses", "alternatives", "controls", "acceptance",
             "stopping_rule", "status")
CRITERIA = ("hypotheses", "alternatives", "controls", "acceptance")
STATE_GITIGNORE = ".lock\n*.tmp\n"
STATE_GITATTRIBUTES = "log.jsonl merge=union\n"
CHARS_PER_TOKEN = 4.0


class StateError(ValueError):
    pass


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def after(first, second):
    """True if ISO time `first` is strictly later than `second`."""
    return datetime.datetime.fromisoformat(first) > datetime.datetime.fromisoformat(second)


def tokens(text, ratio=CHARS_PER_TOKEN):
    """Approximate token count; reported as an estimate everywhere."""
    return int(len(text) / ratio + 0.999)


def git_revision(root):
    """HEAD plus a dirty marker, or None outside Git; recorded on evidence."""
    try:
        head = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True,
                              text=True, check=True).stdout.strip()
        dirty = subprocess.run(["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no"],
                               capture_output=True, text=True, check=True).stdout.strip()
        return head + ("+dirty" if dirty else "")
    except (OSError, subprocess.CalledProcessError):
        return None


def framework_version(root):
    for path in (Path(root) / ".agentg/VERSION", FRAMEWORK / "VERSION"):
        if path.is_file():
            return path.read_text().strip()
    return "unknown"


def parse_hypotheses(text):
    """'H1: statement => prediction; H2: ...' keeps the CLI one-line friendly."""
    hypotheses = []
    for index, part in enumerate(p for p in text.split(";") if p.strip()):
        label, _, rest = part.partition(":") if ":" in part else (f"H{index + 1}", "", part)
        statement, _, prediction = rest.partition("=>")
        hypotheses.append({"id": label.strip(), "statement": statement.strip(),
                           "prediction": prediction.strip(), "status": "untested"})
    return hypotheses


@contextlib.contextmanager
def locked(root, timeout=30):
    """Serialize state changes on one checkout; yields a freshly loaded Project."""
    path = Path(root) / ".agentg/state/.lock"
    deadline = time.time() + timeout
    while True:
        try:
            handle = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(handle, f"{os.getpid()} {now()}\n".encode())
            os.close(handle)
            break
        except FileExistsError:
            try:
                if time.time() - path.stat().st_mtime > STALE_LOCK_SECONDS:
                    path.unlink()  # left by a crashed process
                    continue
            except FileNotFoundError:
                continue
            if time.time() > deadline:
                raise StateError(f"State is locked by another process: {path}") from None
            time.sleep(0.05)
    try:
        yield Project(root)
    finally:
        try:
            path.unlink()
        except FileNotFoundError:
            pass


def find_root(start="."):
    path = Path(start).absolute()
    for candidate in (path, *path.parents):
        if (candidate / ".agentg/state/project.json").is_file():
            return candidate
    raise StateError("No .agentg/state/project.json here or above; run `agentg init --state-only`")


class Project:
    """Loads and writes state records; every mutation is logged."""

    def __init__(self, root):
        self.root = Path(root)
        self.state = self.root / ".agentg/state"
        self.meta = json.loads((self.state / "project.json").read_text())
        # Linked Git worktrees get an ID suffix so parallel branches never collide.
        self.id_suffix = ("-" + re.sub(r"[^A-Za-z0-9_-]", "-", self.root.name)
                          if (self.root / ".git").is_file() else "")
        self.records = {kind: {} for kind in KINDS}
        for kind, folder in KINDS.items():
            directory = self.state / folder
            if directory.is_dir():
                for path in sorted(directory.glob("*.json")):
                    record = json.loads(path.read_text())
                    if record.get("id") != path.stem:
                        raise StateError(f"{path}: id does not match filename")
                    self.records[kind][path.stem] = record
        for e in self.records["evidence"].values():
            e.pop("superseded_by", None)
        for e in self.records["evidence"].values():
            if e.get("supersedes") in self.records["evidence"]:
                self.records["evidence"][e["supersedes"]]["superseded_by"] = e["id"]

    # -- persistence -------------------------------------------------------
    def _write(self, path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
        temporary.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
        os.replace(temporary, path)  # atomic on POSIX; no partial records

    def save(self, kind, record, event, actor=None):
        stored = {k: v for k, v in record.items() if k != "superseded_by"}  # derived on load
        self._write(self.state / KINDS[kind] / f"{record['id']}.json", stored)
        self.records[kind][record["id"]] = record
        entry = {"time": now(), "event": event, "kind": kind, "id": record["id"]}
        if actor:
            entry["actor"] = actor
        with (self.state / "log.jsonl").open("a") as handle:
            handle.write(json.dumps(entry, sort_keys=True) + "\n")

    def get(self, kind, ident):
        try:
            return self.records[kind][ident]
        except KeyError:
            raise StateError(f"Unknown {kind}: {ident}") from None

    def next_id(self, kind):
        numbers = [int(m.group(1)) for i in self.records[kind]
                   for m in [re.fullmatch(PREFIX[kind] + r"(\d+)(?:-.*)?", i)] if m]
        return f"{PREFIX[kind]}{max(numbers, default=0) + 1:03d}{self.id_suffix}"

    # -- creation ----------------------------------------------------------
    def add(self, kind, fields, actor=None):
        if kind not in KINDS:
            raise StateError(f"Kind must be one of {', '.join(KINDS)}")
        record = {key: value for key, value in fields.items() if value not in (None, "")}
        forbidden = sorted(PROTECTED & set(record))
        if "status" in record and kind in PROTECTED_STATUS:
            forbidden.append("status")
        if forbidden:
            raise StateError(f"Set {', '.join(forbidden)} through commands (claim, done, freeze, "
                             "decide, conclude), not add")
        if "id" in record and not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}", str(record["id"])):
            raise StateError("id must be letters, digits, '_' or '-'")
        for key in LIST_FIELDS & set(record):
            if isinstance(record[key], str):
                record[key] = [v.strip() for v in record[key].split(",") if v.strip()]
        record.setdefault("id", self.next_id(kind))
        if record["id"] in self.records[kind]:
            raise StateError(f"{record['id']} already exists")
        record["created"] = now()
        defaults = {
            "spec": {"status": "active", "kind": "engineering"},
            "task": {"status": "todo", "depends_on": [], "paths": []},
            "decision": {"status": "pending", "needs_human": True, "blocks": []},
            "lesson": {"scope": "project", "private": True, "status": "noted"},
            "evidence": {"outcome": "n/a", "artifacts": [], "level": "execution"},
        }[kind]
        for key, value in defaults.items():
            record.setdefault(key, value)
        for flag in ("needs_human", "private"):
            if isinstance(record.get(flag), str):
                record[flag] = record[flag].lower() in ("1", "true", "yes")
        if kind == "spec" and "hypotheses" in record and isinstance(record["hypotheses"], str):
            record["hypotheses"] = parse_hypotheses(record["hypotheses"])
        if kind == "evidence":
            self._hash_artifacts(record)
            record.setdefault("revision", git_revision(self.root))
            corrected = self.records["evidence"].get(record.get("supersedes", ""), {})
            for key in ("task", "spec", "hypothesis"):  # a correction inherits its target
                if corrected.get(key):
                    record.setdefault(key, corrected[key])
            task = self.records["task"].get(record.get("task", ""), {})
            if not corrected:
                record.setdefault("spec", task.get("spec"))  # inferred, not re-typed
            if not corrected and record.get("outcome") != "n/a" and task.get("tests_hypothesis"):
                record.setdefault("hypothesis", task["tests_hypothesis"])
            record = {k: v for k, v in record.items() if v is not None}
            if record.get("supersedes"):
                old = self.records["evidence"].get(record["supersedes"])
                if not old:
                    raise StateError(f"unknown evidence {record['supersedes']}")
                if old.get("superseded_by"):
                    raise StateError(f"{old['id']} is already superseded by {old['superseded_by']}")
                for key in ("task", "spec", "hypothesis"):
                    if old.get(key) != record.get(key):
                        raise StateError(f"a correction must keep {key}={old.get(key)}; "
                                         "record new evidence instead")
                # A correction keeps the original's time: it cannot launder
                # pre-freeze evidence into confirmatory evidence.
                record["observed"] = old.get("observed", old["created"])
        problems = self.record_problems(kind, record)
        if problems:
            raise StateError("; ".join(problems))
        self.save(kind, record, "add", actor)
        if kind == "evidence" and record.get("supersedes"):
            self.records["evidence"][record["supersedes"]]["superseded_by"] = record["id"]
        return record

    def _hash_artifacts(self, record):
        hashes = {}
        for name in record.get("artifacts", []):
            path = self.root / name
            if not path.is_file():
                raise StateError(f"artifact not found: {name} (record outputs after they exist)")
            hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        if hashes:
            record["sha256"] = hashes

    # -- rules ---------------------------------------------------------------
    def record_problems(self, kind, r):
        p = []
        if kind == "spec":
            if r.get("status", "active") not in ("active", "closed"):
                p.append(f"{r['id']}: status must be active or closed")
            if r["kind"] not in SPEC_KINDS:
                p.append(f"{r['id']}: kind must be one of {SPEC_KINDS}")
            if not r.get("title"):
                p.append(f"{r['id']}: title required")
            if r["kind"] == "hypothesis":
                for field in ("question", "hypotheses", "alternatives", "controls", "acceptance"):
                    if not r.get(field):
                        p.append(f"{r['id']}: hypothesis spec requires {field}")
                ids = [h.get("id") for h in r.get("hypotheses", [])]
                if len(ids) != len(set(ids)):
                    p.append(f"{r['id']}: duplicate hypothesis ids")
                for h in r.get("hypotheses", []):
                    if not h.get("prediction"):
                        p.append(f"{r['id']}/{h.get('id')}: hypothesis requires a prediction")
                    if h.get("status", "untested") not in HYPOTHESIS_STATES:
                        p.append(f"{r['id']}/{h.get('id')}: invalid status")
            if r["kind"] == "exploratory":
                for field in ("question", "stopping_rule"):
                    if not r.get(field):
                        p.append(f"{r['id']}: exploratory spec requires {field}")
            if r["kind"] == "engineering" and not r.get("acceptance"):
                p.append(f"{r['id']}: engineering spec requires acceptance criteria")
        elif kind == "task":
            if not r.get("title"):
                p.append(f"{r['id']}: title required")
            if r["status"] not in TASK_STATES:
                p.append(f"{r['id']}: invalid status {r['status']}")
            for ref, k in [(d, "task") for d in r.get("depends_on", [])] + \
                          ([(r["spec"], "spec")] if r.get("spec") else []):
                if ref not in self.records[k] and ref != r["id"]:
                    p.append(f"{r['id']}: unknown {k} {ref}")
            if r.get("tests_hypothesis"):
                spec = self.records["spec"].get(r.get("spec", ""), {})
                if r["tests_hypothesis"] not in {h["id"] for h in spec.get("hypotheses", [])}:
                    p.append(f"{r['id']}: tests_hypothesis must name a hypothesis of its spec")
            if r["id"] in r.get("depends_on", []):
                p.append(f"{r['id']}: depends on itself")
            if r["status"] == "claimed" and not r.get("owner"):
                p.append(f"{r['id']}: claimed without owner")
        elif kind == "evidence":
            if r.get("level") not in LEVELS:
                p.append(f"{r['id']}: level must be one of {LEVELS}")
            if r.get("outcome") not in OUTCOMES:
                p.append(f"{r['id']}: outcome must be one of {OUTCOMES}")
            if not r.get("summary"):
                p.append(f"{r['id']}: summary required")
            if r.get("task") and r["task"] not in self.records["task"]:
                p.append(f"{r['id']}: unknown task {r['task']}")
            if r.get("hypothesis"):
                spec = self.records["spec"].get(r.get("spec", ""))
                if not spec or r["hypothesis"] not in {h["id"] for h in spec.get("hypotheses", [])}:
                    p.append(f"{r['id']}: hypothesis needs a spec that defines it")
                if r["outcome"] in ("supports", "refutes") and r.get("level") not in SUPPORTING_LEVELS:
                    p.append(f"{r['id']}: {r.get('level')} evidence cannot {r['outcome'][:-1]} a "
                             "hypothesis; successful execution is not scientific support")
        elif kind == "decision":
            if not r.get("question"):
                p.append(f"{r['id']}: question required")
            for t in r.get("blocks", []):
                if t not in self.records["task"]:
                    p.append(f"{r['id']}: blocks unknown task {t}")
        elif kind == "lesson":
            if r.get("kind") not in ("failure", "inefficiency", "success"):
                p.append(f"{r['id']}: kind must be failure, inefficiency or success")
            if r.get("scope") not in ("project", "general"):
                p.append(f"{r['id']}: scope must be project or general")
            if not r.get("text"):
                p.append(f"{r['id']}: text required")
        return p

    def blocking_decisions(self, task_id):
        return [d for d in self.records["decision"].values()
                if d["status"] == "pending" and task_id in d.get("blocks", [])]

    def eligibility(self, task):
        """Return reasons a task cannot start; empty means eligible."""
        reasons = []
        if task["status"] != "todo":
            reasons.append(f"status is {task['status']}")
        for dep in task.get("depends_on", []):
            status = self.records["task"].get(dep, {}).get("status", "missing")
            if status != "done":
                reasons.append(f"waits for {dep} ({status})")
        for d in self.blocking_decisions(task["id"]):
            reasons.append(f"waits for decision {d['id']}")
        spec = self.records["spec"].get(task.get("spec", ""))
        if spec and spec["kind"] == "hypothesis" and not spec.get("frozen") \
                and task.get("tests_hypothesis"):
            reasons.append(f"{spec['id']} criteria not frozen")
        if spec and spec.get("status") == "closed":
            reasons.append(f"{spec['id']} is closed")
        for other in self.records["task"].values():
            if other["status"] == "claimed" and other["id"] != task["id"] and any(
                    self._overlap(a, b) for a in task.get("paths", []) for b in other.get("paths", [])):
                reasons.append(f"write paths overlap {other['id']} claimed by {other.get('owner')}")
        return reasons

    def eligible(self):
        return [t for t in self.records["task"].values() if not self.eligibility(t)]

    @staticmethod
    def _overlap(a, b):
        pa, pb = Path(a).parts, Path(b).parts
        n = min(len(pa), len(pb))
        return pa[:n] == pb[:n]

    def transition(self, task_id, target, actor=None, **fields):
        task = self.get("task", task_id)
        if target == "claimed" and task["status"] == "claimed":
            if task.get("owner") == fields.get("owner"):
                return task  # already yours: continue it
            raise StateError(f"{task_id} is claimed by {task.get('owner')}; pick another task "
                             "or ask them to release it")
        if target not in TRANSITIONS[task["status"]]:
            raise StateError(f"{task_id}: cannot move {task['status']} -> {target}")
        if target == "claimed":
            reasons = self.eligibility(task)
            if reasons:
                raise StateError(f"{task_id} not eligible: " + "; ".join(reasons))
            if not fields.get("owner"):
                raise StateError("claim requires --owner")
        if target == "done":
            cited = [e for e in self.records["evidence"].values() if e.get("task") == task_id]
            if not cited:
                raise StateError(f"{task_id}: record evidence citing this task before done")
        if target in ("blocked", "failed") and not fields.get("reason"):
            raise StateError(f"{target} requires --reason")
        if target == "done":
            fields.setdefault("completed_by", task.get("owner"))
        if target in ("todo", "done", "cancelled"):
            fields.setdefault("owner", None)
        if target in ("todo", "claimed", "done"):
            fields.setdefault("reason", None)
        task.update({k: v for k, v in fields.items()})
        task = {k: v for k, v in task.items() if v is not None}
        task["status"] = target
        task["updated"] = now()
        self.save("task", task, f"status:{target}", actor)
        return task

    def freeze(self, spec_id, actor=None):
        spec = self.get("spec", spec_id)
        if spec.get("frozen"):
            raise StateError(f"{spec_id} already frozen at {spec['frozen']}")
        problems = self.record_problems("spec", spec)
        if problems:
            raise StateError("; ".join(problems))
        spec["frozen"] = now()
        self.save("spec", spec, "freeze", actor)
        return spec

    def conclude(self, spec_id, hypothesis_id, status, evidence_ids, actor=None, revise=False):
        spec = self.get("spec", spec_id)
        if status not in HYPOTHESIS_STATES[1:]:
            raise StateError(f"status must be one of {HYPOTHESIS_STATES[1:]}")
        if not spec.get("frozen"):
            raise StateError(f"{spec_id}: freeze acceptance criteria before concluding")
        hypothesis = next((h for h in spec.get("hypotheses", []) if h["id"] == hypothesis_id), None)
        if not hypothesis:
            raise StateError(f"{spec_id} has no hypothesis {hypothesis_id}")
        evidence = [self.get("evidence", e) for e in evidence_ids]
        if not evidence:
            candidates = [e["id"] for e in self.records["evidence"].values()
                          if e.get("spec") == spec_id and e.get("hypothesis") == hypothesis_id
                          and not e.get("superseded_by")]
            raise StateError(f"conclude requires --evidence; evidence bearing on "
                             f"{spec_id}/{hypothesis_id}: {', '.join(candidates) or 'none'}")
        if hypothesis.get("status", "untested") != "untested" and not revise:
            raise StateError(f"{spec_id}/{hypothesis_id} is already {hypothesis['status']}; "
                             "pass --revise to record a revised conclusion")
        for e in evidence:
            if e.get("hypothesis") != hypothesis_id or e.get("spec") != spec_id:
                raise StateError(f"{e['id']} does not bear on {spec_id}/{hypothesis_id}")
            if e.get("superseded_by"):
                raise StateError(f"{e['id']} is superseded by {e['superseded_by']}")
        wanted = {"supported": "supports", "refuted": "refutes"}.get(status)
        if wanted:
            usable = [e for e in evidence if e["outcome"] == wanted
                      and self.confirmatory(e, spec)]
            if not usable:
                raise StateError(f"'{status}' needs pre-registered {'/'.join(SUPPORTING_LEVELS)} "
                                 f"evidence with outcome '{wanted}' recorded after freezing; "
                                 "use 'inconclusive' otherwise")
            opposite = {"supports": "refutes", "refutes": "supports"}[wanted]
            conflicting = [e["id"] for e in self.records["evidence"].values()
                           if e.get("spec") == spec_id and e.get("hypothesis") == hypothesis_id
                           and e["outcome"] == opposite and self.confirmatory(e, spec)]
            if conflicting:
                raise StateError(f"current confirmatory evidence {', '.join(conflicting)} points the "
                                 "other way; conclude 'inconclusive' or supersede it with a reason")
        hypothesis.update(status=status, evidence=list(evidence_ids), concluded=now())
        self.save("spec", spec, f"conclude:{hypothesis_id}:{status}", actor)
        return spec

    @staticmethod
    def confirmatory(e, spec):
        """Analysis/independent, current, and first observed after the criteria were frozen."""
        return (e["level"] in SUPPORTING_LEVELS and not e.get("superseded_by")
                and bool(spec.get("frozen"))
                and after(e.get("observed", e["created"]), spec["frozen"]))

    def amend(self, spec_id, fields, reason, actor=None):
        """Change a spec with a recorded reason. Changing frozen criteria re-freezes
        them, so only evidence recorded after the amendment can settle a hypothesis."""
        spec = self.get("spec", spec_id)
        if not reason:
            raise StateError("amend requires --reason")
        unknown = sorted(set(fields) - set(AMENDABLE))
        if unknown:
            raise StateError(f"cannot amend {', '.join(unknown)}; amendable: {', '.join(AMENDABLE)}")
        if isinstance(fields.get("hypotheses"), str):
            fields["hypotheses"] = parse_hypotheses(fields["hypotheses"])
        for key in set(LIST_FIELDS) & set(fields):
            if isinstance(fields[key], str):
                fields[key] = [v.strip() for v in fields[key].split(",") if v.strip()]
        changes = {k: [spec.get(k), v] for k, v in fields.items() if spec.get(k) != v}
        if not changes:
            raise StateError("no change")
        updated = dict(spec, **fields)
        problems = self.record_problems("spec", updated)
        if problems:
            raise StateError("; ".join(problems))
        refrozen = bool(spec.get("frozen")) and bool(set(changes) & set(CRITERIA))
        if refrozen:
            updated["frozen"] = now()
            for h in updated.get("hypotheses", []):
                h.update(status="untested")
                for key in ("evidence", "concluded"):
                    h.pop(key, None)
        updated.setdefault("amendments", []).append(
            {"time": now(), "reason": reason, "changes": changes, "refrozen": refrozen})
        self.save("spec", updated, "amend", actor)
        return updated

    def decide(self, decision_id, choice, by, rationale=""):
        decision = self.get("decision", decision_id)
        if decision["status"] != "pending":
            raise StateError(f"{decision_id} already {decision['status']}")
        if not choice or not by:
            raise StateError("decide requires --choice and --by")
        humans = self.meta.get("humans") or []
        if decision.get("needs_human") and humans and by not in humans:
            raise StateError(f"{decision_id} needs a person listed in project.json humans "
                             f"({', '.join(humans)}); agents must not decide it")
        if decision.get("options") and choice not in decision["options"]:
            raise StateError(f"choice must be one of {decision['options']}")
        decision.update(status="decided", decision=choice, by=by, rationale=rationale, decided=now())
        self.save("decision", decision, "decide", by)
        return decision

    def validate(self):
        problems = []
        for kind, records in self.records.items():
            for record in records.values():
                problems.extend(self.record_problems(kind, record))
        tasks = self.records["task"]
        state = {}

        def visit(node, trail):
            if state.get(node) == 1:
                problems.append("dependency cycle: " + " -> ".join(trail + [node]))
                return
            if state.get(node) == 2 or node not in tasks:
                return
            state[node] = 1
            for dep in tasks[node].get("depends_on", []):
                visit(dep, trail + [node])
            state[node] = 2
        for node in tasks:
            visit(node, [])
        for t in tasks.values():
            if t["status"] in ("claimed", "done"):
                for dep in t.get("depends_on", []):
                    if tasks.get(dep, {}).get("status") != "done":
                        problems.append(f"{t['id']} is {t['status']} before dependency {dep} is done")
            if t["status"] == "done" and not any(e.get("task") == t["id"]
                                                 for e in self.records["evidence"].values()):
                problems.append(f"{t['id']} done without evidence")
        for spec in self.records["spec"].values():
            for h in spec.get("hypotheses", []):
                if h.get("status") in ("supported", "refuted"):
                    wanted = "supports" if h["status"] == "supported" else "refutes"
                    ok = [e for e in h.get("evidence", [])
                          if self.records["evidence"].get(e, {}).get("outcome") == wanted
                          and self.confirmatory(self.records["evidence"][e], spec)]
                    if not ok:
                        problems.append(f"{spec['id']}/{h['id']} {h['status']} without "
                                        "qualifying analysis/independent evidence")
        stale = self.stale_evidence()
        problems.extend(f"{e}: {why}" for e, why in stale.items())
        evidence = self.records["evidence"]
        for spec in self.records["spec"].values():
            for h in spec.get("hypotheses", []):
                weak = [e for e in h.get("evidence", []) if e in stale or
                        evidence.get(e, {}).get("superseded_by")]
                if h.get("status", "untested") != "untested" and weak:
                    problems.append(f"{spec['id']}/{h['id']} conclusion rests on stale or "
                                    f"superseded evidence {', '.join(weak)}; re-examine")
        for t in tasks.values():
            current = [e["id"] for e in evidence.values()
                       if e.get("task") == t["id"] and not e.get("superseded_by")]
            if t["status"] == "done" and current and all(e in stale for e in current):
                problems.append(f"{t['id']} done but all its evidence is stale")
        problems.extend(self.unlogged_changes())
        return problems

    def stale_evidence(self):
        """Evidence whose recorded artifacts are missing or changed: {id: reason}."""
        stale = {}
        for e in self.records["evidence"].values():
            if e.get("superseded_by"):
                continue
            for name, expected in e.get("sha256", {}).items():
                path = self.root / name
                if not path.is_file():
                    stale[e["id"]] = f"artifact missing: {name}"
                elif hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                    stale[e["id"]] = f"artifact changed since recorded: {name}"
        return stale

    def unlogged_changes(self):
        """Tamper evidence, not security: protected changes need a matching log event."""
        log = self.state / "log.jsonl"
        if not log.is_file():
            return []
        events = set()
        for line in log.read_text().splitlines():
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            events.add((entry.get("id"), entry.get("event", "").split(":")[0]))
            if entry.get("event", "").startswith("conclude:"):
                events.add((entry["id"], entry["event"].split(":")[1]))
        problems = []
        for d in self.records["decision"].values():
            if d["status"] != "pending" and (d["id"], "decide") not in events:
                problems.append(f"{d['id']} decided without a logged `decide` command")
        for spec in self.records["spec"].values():
            if spec.get("frozen") and not ({(spec["id"], "freeze"), (spec["id"], "amend")} & events):
                problems.append(f"{spec['id']} frozen without a logged `freeze` command")
            for h in spec.get("hypotheses", []):
                if h.get("status", "untested") != "untested" and (spec["id"], h["id"]) not in events:
                    problems.append(f"{spec['id']}/{h['id']} concluded without a logged `conclude`")
        return problems

    # -- views ---------------------------------------------------------------
    def summary(self):
        tasks = self.records["task"].values()
        counts = {s: sum(1 for t in tasks if t["status"] == s) for s in TASK_STATES}
        return {
            "project": self.meta.get("name", self.root.name),
            "objectives": self.meta.get("objectives", []),
            "tasks": counts,
            "eligible": [t["id"] for t in self.eligible()],
            "claimed": {t["id"]: t.get("owner") for t in tasks if t["status"] == "claimed"},
            "blocked": {t["id"]: t.get("reason") for t in tasks if t["status"] == "blocked"},
            "human_decisions": [d["id"] for d in self.records["decision"].values()
                                if d["status"] == "pending" and d.get("needs_human")],
            "hypotheses": {f"{s['id']}/{h['id']}": h.get("status", "untested")
                           for s in self.records["spec"].values() if s.get("status") != "closed"
                           for h in s.get("hypotheses", [])},
        }


# -- context packets ---------------------------------------------------------
def guidance_path(root, relative):
    """Prefer the project's staged bundle, then this framework checkout."""
    staged = Path(root) / ".agentg" / relative
    if staged.is_file():
        return staged
    canonical = {"constitution.md": "foundation/constitution.md",
                 "project.md": None}.get(relative)
    if relative.startswith("roles/"):
        canonical = "foundation/" + relative
    if relative.startswith("skills/"):
        canonical = relative
    if canonical and (FRAMEWORK / canonical).is_file():
        return FRAMEWORK / canonical
    return None


def _fmt(record, keys):
    return "\n".join(f"- {k}: {record[k] if not isinstance(record[k], list) else '; '.join(map(str, record[k]))}"
                     for k in keys if record.get(k) not in (None, "", []))


def packet_items(project, task_id):
    """Ordered (tier, name, text, retrieve) tuples. Tier 0 is never omitted."""
    task = project.get("task", task_id)
    items = []
    header = (f"# Task packet {task_id}: {task['title']}\n"
              f"Project: {project.meta.get('name', project.root.name)}. agentG "
              f"{framework_version(project.root)}. Generated from "
              f".agentg/state; do not edit. Status: {task['status']}"
              f"{', owner ' + task['owner'] if task.get('owner') else ''}.\n"
              f"Commands: `agentg done {task_id} --evidence \"what was shown\" --level "
              f"execution|regression|analysis|independent [--outcome supports|refutes|inconclusive] "
              f"[--artifacts path]`; `agentg conclude SPEC HYP STATUS --evidence ID`; "
              f"`agentg handoff {task_id} \"text\"`; `agentg block {task_id} --reason \"...\"`.\n")
    body = _fmt(task, ["description", "acceptance", "paths", "role", "skills", "depends_on"])
    out = project.meta.get("outputs", "outputs")
    items.append((0, "task", header + body + f"\n- outputs: {out}/{task_id}/\n", f"agentg show {task_id}"))
    constraints = project.meta.get("constraints", [])
    if constraints:
        items.append((0, "constraints", "## Project constraints (binding)\n" +
                      "\n".join(f"- {c}" for c in constraints) + "\n", "project.json"))
    spec = project.records["spec"].get(task.get("spec", ""))
    if spec:
        text = f"## Specification {spec['id']} ({spec['kind']}): {spec['title']}\n"
        text += _fmt(spec, ["question", "acceptance", "controls", "alternatives",
                            "stopping_rule", "frozen"]) + "\n"
        for a in spec.get("amendments", [])[-2:]:
            text += f"- amended {a['time']}: {a['reason']} ({', '.join(a['changes'])})\n"
        for h in spec.get("hypotheses", []):
            text += f"- {h['id']} [{h.get('status', 'untested')}]: {h['statement']} => predicts {h['prediction']}\n"
        text += ("Execution success is not support. Conclude only with "
                 "`agentg conclude`; negative or inconclusive results are valid.\n")
        items.append((0, "spec", text, f"agentg show {spec['id']}"))
    related = [d for d in project.records["decision"].values() if task_id in d.get("blocks", [])]
    if related:  # pending ones gate the task; decided ones bind how it is done
        items.append((0, "decisions", "## Decisions governing this task\n" + "\n".join(
            f"- {d['id']} PENDING: {d['question']} (needs human: {d.get('needs_human')})"
            if d["status"] == "pending" else
            f"- {d['id']} DECIDED by {d.get('by')}: {d['question']} -> {d.get('decision')}"
            f"{' (' + d['rationale'] + ')' if d.get('rationale') else ''}"
            for d in related) + "\n", "agentg status"))
    path = guidance_path(project.root, "constitution.md")
    if path:
        items.append((0, "constitution", path.read_text(), str(path)))
    if task.get("handoff"):
        note = task["handoff"]
        if len(note) > HANDOFF_CHARS:
            note = note[:HANDOFF_CHARS] + f" [truncated; full text: agentg show {task_id}]"
        items.append((0, "handoff", f"## Latest handoff\n{note}\n", f"agentg show {task_id}"))
    if task.get("role"):
        path = guidance_path(project.root, f"roles/{task['role']}.md")
        if path:
            items.append((1, f"role:{task['role']}", path.read_text(), str(path)))
    stale = project.stale_evidence() if task.get("depends_on") else {}
    for dep in task.get("depends_on", []):
        evidence = [e for e in project.records["evidence"].values()
                    if e.get("task") == dep and not e.get("superseded_by")]
        text = f"## Result of dependency {dep}\n" + "\n".join(
            f"- {e['id']} [{e['level']}, {e['outcome']}]"
            f"{' [STALE: ' + stale[e['id']] + ']' if e['id'] in stale else ''}: {e['summary']}"
            for e in evidence) + "\n"
        tier = 0 if any(e["id"] in stale for e in evidence) else 2  # never hide staleness
        items.append((tier, f"dependency:{dep}", text, f"agentg show {dep}"))
    for skill in task.get("skills", []):
        path = guidance_path(project.root, f"skills/{skill}/SKILL.md")
        if path:
            items.append((3, f"skill:{skill}", path.read_text(), str(path)))
    profile = project.root / ".agentg/project.md"
    if profile.is_file():
        items.append((4, "project-profile", profile.read_text(), ".agentg/project.md"))
    return items


def build_packet(project, task_id, budget=None, ratio=None):
    """Assemble a packet whose measured size never exceeds the budget.

    Tier 0 is never cut (error instead). Optional items are added in tier order
    and inclusion stops at the first item that does not fit, so a lower tier
    never displaces a higher one. Omissions are always listed."""
    budget = project.meta.get("context_budget_tokens", DEFAULT_BUDGET) if budget is None else budget
    ratio = ratio or project.meta.get("chars_per_token", CHARS_PER_TOKEN)
    items = packet_items(project, task_id)
    essential = [(n, t) for tier, n, t, _ in items if tier == 0]
    optional = sorted((i for i in items if i[0] > 0), key=lambda i: i[0])

    def render(included, omitted, compact=False):
        text = "\n".join(t.rstrip() + "\n" for _, t in included)
        if omitted and compact:
            text += (f"\n## Omitted to fit budget\n- {len(omitted)} item(s); list them with "
                     f"`agentg context {task_id} --stats`\n")
        elif omitted:
            text += "\n## Omitted to fit budget (retrieve only if needed)\n" + "\n".join(
                f"- {n} (~{tokens(t, ratio)} tokens): {r}" for _, n, t, r in omitted) + "\n"
        return text

    if tokens(render(essential, optional, compact=True), ratio) > budget:
        detail = ", ".join(f"{n}={tokens(t, ratio)}" for n, t in essential)
        need = tokens(render(essential, optional, compact=True), ratio)
        raise StateError(f"Essential context needs ~{need} tokens, over budget {budget} "
                         f"({detail}). Raise --budget; essential items are never truncated.")
    included, remaining = list(essential), list(optional)
    while remaining:
        candidate = included + [remaining[0][1:3]]
        if tokens(render(candidate, remaining[1:]), ratio) > budget and \
                tokens(render(candidate, remaining[1:], compact=True), ratio) > budget:
            break
        included, remaining = candidate, remaining[1:]
    text = render(included, remaining)
    if tokens(text, ratio) > budget:
        text = render(included, remaining, compact=True)
    stats = {"budget": budget, "estimated_tokens": tokens(text, ratio), "chars_per_token": ratio,
             "included": {n: tokens(t, ratio) for n, t in included},
             "omitted": {n: tokens(t, ratio) for _, n, t, _ in remaining}}
    return text, stats


# -- adoption --------------------------------------------------------------------
def init_state(target, name, apply=False):
    target = Path(target).absolute()
    path = target / ".agentg/state/project.json"
    if path.exists() or path.is_symlink():
        raise StateError(f"State already exists: {path}")
    meta = {"format": 1, "name": name or target.name, "objectives": [],
            "constraints": [], "humans": [], "context_budget_tokens": DEFAULT_BUDGET,
            "outputs": "outputs"}
    if apply:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x") as handle:
            handle.write(json.dumps(meta, indent=2) + "\n")
        (path.parent / ".gitignore").write_text(STATE_GITIGNORE)
        (path.parent / ".gitattributes").write_text(STATE_GITATTRIBUTES)
    return path, meta


def worktree_preflight(project, task_id):
    """Fail before claiming if the branch or directory already exists."""
    path = Path(project.meta.get("worktree_root") or
                project.root.parent / (project.root.name + "-worktrees")) / task_id
    exists = subprocess.run(["git", "-C", str(project.root), "rev-parse", "--verify", "--quiet",
                             f"refs/heads/agentg/{task_id}"], capture_output=True).returncode == 0
    if exists or path.exists():
        raise StateError(f"branch agentg/{task_id} or {path} already exists; merge or remove it first")


def worktree(project, task_id):
    """Create an isolated Git worktree and branch for a claimed task."""
    base = project.meta.get("worktree_root") or str(project.root.parent / (project.root.name + "-worktrees"))
    path = Path(base) / task_id
    subprocess.run(["git", "-C", str(project.root), "worktree", "add", "-b", f"agentg/{task_id}",
                    str(path)], check=True, capture_output=True, text=True)
    return path
