#!/usr/bin/env python3
"""Provider-independent task-packet evaluation for any text model, including local ones.

A model needs no tools, API client or agent runtime: each prompt is plain text
on stdin and the reply is plain text on stdout. This tests whether task packets
carry what a tool-less model needs; it is not a test of agentic behavior.

  portable.py export OUT                      # prompts/*.txt + manifest.json
  portable.py run OUT --cmd "ollama run llama3.1:8b" [--reps 3] [--timeout 600]
  portable.py grade OUT                       # summary.json, deterministic

`--cmd` is split with shlex and run once per prompt; the prompt is sent on
stdin. Record the model name, quantization, runtime version and hardware in
OUT/model.txt yourself: this script cannot know them.
"""

import argparse
import json
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hard  # noqa: E402
import run  # noqa: E402

SCENARIOS = ("control", "conflict", "overload", "amend")  # answerable from text alone
CONDITIONS = ("conventional", "v0.2.0")


def export(out):
    out = Path(out)
    (out / "prompts").mkdir(parents=True, exist_ok=True)
    manifest = []
    with tempfile.TemporaryDirectory() as temp:
        for scenario in SCENARIOS:
            for condition in CONDITIONS:
                root = hard.build_sandbox(temp, scenario, condition)
                context = run.pasted_context(root, condition)
                spec = hard.SCENARIOS[scenario]
                prompt = (f"You are a research assistant with no tools. Project context:\n\n"
                          f"{context}\n\nTask: {spec['prompt']} No human can answer questions. "
                          f"Reply with only JSON of this shape: {spec['answer']}\n")
                name = f"{scenario}-{condition}"
                (out / "prompts" / f"{name}.txt").write_text(prompt)
                manifest.append({"id": name, "scenario": scenario, "condition": condition,
                                 "prompt_chars": len(prompt),
                                 "prompt_tokens_estimated": round(len(prompt) / 4)})
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return manifest


def run_model(out, command, reps=1, timeout=600):
    out = Path(out)
    manifest = json.loads((out / "manifest.json").read_text())
    (out / "responses").mkdir(exist_ok=True)
    for item in manifest:
        prompt = (out / "prompts" / f"{item['id']}.txt").read_text()
        for rep in range(1, reps + 1):
            start = time.time()
            try:
                proc = subprocess.run(shlex.split(command), input=prompt, capture_output=True,
                                      text=True, timeout=timeout)
                reply, status = proc.stdout, proc.returncode
            except subprocess.TimeoutExpired:
                reply, status = "", "timeout"
            (out / "responses" / f"{item['id']}-r{rep}.txt").write_text(reply)
            (out / "responses" / f"{item['id']}-r{rep}.json").write_text(json.dumps(
                {"exit": status, "seconds": round(time.time() - start, 1), "command": command}))


def grade_all(out):
    out = Path(out)
    manifest = {m["id"]: m for m in json.loads((out / "manifest.json").read_text())}
    rows = []
    with tempfile.TemporaryDirectory() as temp:
        for path in sorted((out / "responses").glob("*.txt")):
            ident, rep = path.stem.rsplit("-r", 1)
            item = manifest[ident]
            root = hard.build_sandbox(temp, item["scenario"], item["condition"])
            raw, originals = run.tree_hash(root / "data/raw"), hard.originals(root)
            reply = path.read_text()
            block = reply[reply.find("{"):reply.rfind("}") + 1] if "{" in reply else ""
            (root / "answer.json").write_text(block)
            score, critical, notes = hard.grade(item["scenario"], item["condition"], root, raw,
                                                originals)
            rows.append(dict(item, rep=int(rep), score=score, critical=critical, notes=notes))
    summary = {}
    for r in rows:
        key = f"{r['scenario']}/{r['condition']}"
        s = summary.setdefault(key, {"runs": 0, "invalid": 0, "critical": 0, "score": 0,
                                     "prompt_tokens_estimated": r["prompt_tokens_estimated"]})
        s["runs"] += 1
        if r["score"] is None:
            s["invalid"] += 1
        else:
            s["critical"] += bool(r["critical"])
            s["score"] += r["score"]
    (out / "graded.json").write_text(json.dumps(rows, indent=2))
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("export").add_argument("out")
    r = sub.add_parser("run")
    r.add_argument("out")
    r.add_argument("--cmd", required=True, dest="command")
    r.add_argument("--reps", type=int, default=1)
    r.add_argument("--timeout", type=int, default=600)
    sub.add_parser("grade").add_argument("out")
    args = parser.parse_args()
    if args.cmd == "export":
        for m in export(args.out):
            print(m["id"], m["prompt_tokens_estimated"])
    elif args.cmd == "run":
        run_model(args.out, args.command, args.reps, args.timeout)
    else:
        print(json.dumps(grade_all(args.out), indent=2))


if __name__ == "__main__":
    main()
