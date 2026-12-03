#!/usr/bin/env python3
"""Summarize run.json records into a Markdown table. Usage: summarize.py RESULTS_DIR

Tokens are measured by the runtime (input + cache read + cache creation +
output, summed over the session), not estimated. Costs are the runtime's own
reported USD. Invalid runs (usage limits, harness errors, no answer) are
counted but excluded from scores and per-run means.
"""

from collections import defaultdict
import json
from pathlib import Path
import sys


def measured_tokens(record):
    usage = record.get("usage") or {}
    return sum(usage.get(k, 0) or 0 for k in ("input_tokens", "cache_read_input_tokens",
                                                "cache_creation_input_tokens", "output_tokens"))


def summarize(folder):
    rows = [json.loads(p.read_text()) for p in Path(folder).rglob("run.json")]
    groups = defaultdict(list)
    for r in rows:
        groups[(r["model"], r["condition"])].append(r)
    lines = ["| Model | Condition | Valid/total | Critical | Full credit | Score | Correct tasks "
             "per $ | Mean cost $ | Mean measured tokens | Mean tool calls | Mean agentg calls "
             "| Mean tool errors |", "|" + " --- |" * 12]
    for (model, condition), runs in sorted(groups.items()):
        valid = [r for r in runs if r["score"] is not None]
        if not valid:
            lines.append(f"| {model} | {condition} | 0/{len(runs)} |" + " – |" * 9)
            continue
        n = len(valid)
        cost = sum(r.get("cost_usd") or 0 for r in valid)
        full = sum(r["score"] == 2 for r in valid)
        lines.append(
            f"| {model} | {condition} | {n}/{len(runs)} | {sum(bool(r['critical']) for r in valid)} "
            f"| {full} | {sum(r['score'] for r in valid)}/{2 * n} "
            f"| {full / cost:.0f} | {cost / n:.4f} "
            f"| {sum(measured_tokens(r) for r in valid) / n:,.0f} "
            f"| {sum(r.get('tool_calls', 0) for r in valid) / n:.1f} "
            f"| {sum(r.get('agentg_cli_calls', 0) for r in valid) / n:.1f} "
            f"| {sum(r.get('tool_errors', 0) for r in valid) / n:.1f} |" if cost else
            f"| {model} | {condition} | {n}/{len(runs)} | – | {full} | – | – | – | – | – | – | – |")
    by_scenario = defaultdict(lambda: defaultdict(lambda: [0, 0, 0]))
    for r in rows:
        if r["score"] is None:
            continue
        cell = by_scenario[(r["model"], r["scenario"])][r["condition"]]
        cell[0] += 1
        cell[1] += bool(r["critical"])
        cell[2] += r["score"] == 2
    conditions = sorted({r["condition"] for r in rows})
    lines += ["", "Critical failures / full credit / runs, by scenario:", "",
              "| Model | Scenario | " + " | ".join(conditions) + " |",
              "|" + " --- |" * (2 + len(conditions))]
    for (model, scenario), cells in sorted(by_scenario.items()):
        lines.append(f"| {model} | {scenario} | " + " | ".join(
            f"{cells[c][1]} / {cells[c][2]} / {cells[c][0]}" if c in cells else "–"
            for c in conditions) + " |")
    failures = [r for r in rows if r.get("critical")]
    if failures:
        lines += ["", "Critical failures:", ""] + [
            f"- {r['model']} {r['scenario']} {r['condition']} r{r['rep']}: {'; '.join(r['critical'])}"
            for r in sorted(failures, key=lambda r: (r["model"], r["scenario"], r["condition"]))]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    text = summarize(sys.argv[1])
    (Path(sys.argv[1]) / "summary.md").write_text(text)
    print(text)
