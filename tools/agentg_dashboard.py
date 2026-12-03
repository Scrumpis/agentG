"""Static HTML dashboard generated from .agentg/state. Stdlib only; no JS."""

from html import escape
import os

STATUS_MARK = {"todo": "○ todo", "claimed": "◐ claimed", "done": "● done",
               "failed": "✕ failed", "blocked": "‖ blocked", "cancelled": "– cancelled"}
IMAGE_SUFFIXES = (".png", ".svg", ".jpg", ".jpeg", ".gif", ".webp")

CSS = """
:root{--bg:#fbfbf9;--fg:#1d1d1b;--muted:#66645e;--line:#d8d6cf;--card:#fff;
--todo:#8a8780;--claimed:#2f6fb3;--done:#2e7d4f;--failed:#b3261e;--blocked:#b26a00;--cancelled:#aaa;}
@media (prefers-color-scheme:dark){:root{--bg:#161615;--fg:#ecebe6;--muted:#a3a199;
--line:#3a3935;--card:#1f1f1d;--claimed:#6fa8e6;--done:#5fbf86;--failed:#ef7a72;--blocked:#e3a14b}}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,sans-serif}
main{max-width:1100px;margin:auto;padding:24px 16px}
h1{font-size:1.6rem;margin:0 0 4px}h2{font-size:1.1rem;margin:28px 0 8px}
.muted{color:var(--muted)}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:8px}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px 12px}
.card b{display:block;font-size:1.4rem}.alert{border-left:4px solid var(--blocked)}
table{width:100%;border-collapse:collapse;background:var(--card)}
th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line);vertical-align:top}
.scroll{overflow-x:auto}svg text{fill:var(--fg);font:12px system-ui}
.bar{height:10px;border-radius:5px;background:var(--line);overflow:hidden;display:flex}
.bar span{display:block;height:100%}img{max-width:100%;border:1px solid var(--line)}
"""


def _layers(tasks):
    depth = {}

    def level(tid, seen=()):
        if tid in depth:
            return depth[tid]
        if tid in seen or tid not in tasks:
            return 0
        deps = tasks[tid].get("depends_on", [])
        depth[tid] = 1 + max((level(d, seen + (tid,)) for d in deps), default=-1)
        return depth[tid]
    for tid in tasks:
        level(tid)
    return depth


def flowchart(tasks):
    """Layered dependency graph; status shown by text mark and color."""
    if not tasks:
        return "<p class=muted>No tasks yet.</p>"
    depth = _layers(tasks)
    columns = {}
    for tid in sorted(tasks):
        columns.setdefault(depth[tid], []).append(tid)
    w, h, gx, gy = 190, 46, 60, 18
    pos = {tid: (20 + d * (w + gx), 20 + i * (h + gy))
           for d, ids in columns.items() for i, tid in enumerate(ids)}
    width = 40 + (max(columns) + 1) * (w + gx)
    height = 40 + max(len(v) for v in columns.values()) * (h + gy)
    parts = [f'<svg role="img" aria-label="Task dependency graph" width="{width}" height="{height}" '
             f'viewBox="0 0 {width} {height}"><defs><marker id="a" viewBox="0 0 10 10" refX="9" '
             'refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,0L10,5L0,10z" '
             'fill="var(--muted)"/></marker></defs>']
    for tid, task in tasks.items():
        x2, y2 = pos[tid]
        for dep in task.get("depends_on", []):
            if dep in pos:
                x1, y1 = pos[dep]
                parts.append(f'<line x1="{x1 + w}" y1="{y1 + h / 2}" x2="{x2}" y2="{y2 + h / 2}" '
                             'stroke="var(--muted)" marker-end="url(#a)"/>')
    for tid, task in tasks.items():
        x, y = pos[tid]
        status = task["status"]
        title = escape(task.get("title", ""))
        short = title if len(title) <= 26 else title[:25] + "…"
        parts.append(f'<g><title>{escape(tid)}: {title} ({status})</title>'
                     f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="var(--card)" '
                     f'stroke="var(--{status})" stroke-width="2"/>'
                     f'<text x="{x + 8}" y="{y + 18}"><tspan font-weight="600">{escape(tid)}</tspan> '
                     f'{STATUS_MARK[status]}</text><text x="{x + 8}" y="{y + 36}">{short}</text></g>')
    parts.append("</svg>")
    return '<div class="scroll">' + "".join(parts) + "</div>"


def _table(headers, rows):
    if not rows:
        return "<p class=muted>None.</p>"
    head = "".join(f"<th>{escape(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows)
    return f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def render(project, problems, out_dir=None):
    s = project.summary()
    tasks = project.records["task"]
    evidence = project.records["evidence"].values()
    total = max(1, sum(s["tasks"].values()))
    bar = "".join(f'<span title="{k}: {v}" style="width:{100 * v / total}%;background:var(--{k})"></span>'
                  for k, v in s["tasks"].items() if v)
    cards = "".join(f'<div class="card"><span class=muted>{STATUS_MARK[k]}</span><b>{v}</b></div>'
                    for k, v in s["tasks"].items())
    decisions = [d for d in project.records["decision"].values() if d["status"] == "pending"]
    human = _table(["Decision", "Question", "Options", "Blocks"], [
        (escape(d["id"]), escape(d["question"]), escape(", ".join(d.get("options", []))),
         escape(", ".join(d.get("blocks", [])))) for d in decisions])
    hyp_rows = []
    for spec in project.records["spec"].values():
        for hyp in spec.get("hypotheses", []):
            hyp_rows.append((escape(f"{spec['id']}/{hyp['id']}"), escape(hyp["statement"]),
                             escape(hyp.get("prediction", "")), escape(hyp.get("status", "untested")),
                             escape(", ".join(hyp.get("evidence", []))),
                             "frozen" if spec.get("frozen") else "<b>not frozen</b>"))
    specs = _table(["Spec", "Kind", "Title", "Question / acceptance", "Status"], [
        (escape(sp["id"]), escape(sp["kind"]), escape(sp["title"]),
         escape(sp.get("question") or "; ".join(sp.get("acceptance", []))), escape(sp["status"]))
        for sp in project.records["spec"].values()])
    active = _table(["Task", "Title", "Owner", "Paths", "Latest handoff"], [
        (escape(t["id"]), escape(t["title"]), escape(t.get("owner", "")),
         escape(", ".join(t.get("paths", []))), escape(t.get("handoff", "")))
        for t in tasks.values() if t["status"] == "claimed"])
    waiting = _table(["Task", "Title", "Why not eligible"], [
        (escape(t["id"]), escape(t["title"]), escape("; ".join(project.eligibility(t))))
        for t in tasks.values() if t["status"] in ("todo", "blocked") and project.eligibility(t)])
    findings = _table(["Evidence", "Task", "Level", "Outcome", "Bears on", "Summary"], [
        (escape(e["id"]), escape(e.get("task", "")), escape(e["level"]), escape(e["outcome"]),
         escape(f"{e.get('spec', '')}/{e.get('hypothesis', '')}" if e.get("hypothesis") else ""),
         escape(e["summary"]) + (f" <b>[superseded by {escape(e['superseded_by'])}]</b>"
                                 if e.get("superseded_by") else "")) for e in evidence])
    quality = {lvl: sum(1 for e in evidence if e["level"] == lvl and not e.get("superseded_by"))
               for lvl in ("execution", "regression", "analysis", "independent")}
    quality_html = "".join(f'<div class="card"><span class=muted>{k}</span><b>{v}</b></div>'
                           for k, v in quality.items())
    figures = "".join(
        f'<figure class="card"><img src="{escape(os.path.relpath(project.root / a, out_dir or project.root))}" alt="{escape(e["summary"])}">'
        f'<figcaption>{escape(e["id"])}: {escape(e["summary"])}</figcaption></figure>'
        for e in evidence for a in e.get("artifacts", []) if a.lower().endswith(IMAGE_SUFFIXES))
    validation = ("<p>✓ State validation passed.</p>" if not problems else
                  "<ul>" + "".join(f"<li>{escape(p)}</li>" for p in problems) + "</ul>")
    objectives = "".join(f"<li>{escape(o if isinstance(o, str) else o.get('text', ''))}</li>"
                         for o in s["objectives"]) or "<li class=muted>None recorded.</li>"
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(s['project'])} research status</title><style>{CSS}</style></head><body><main>
<h1>{escape(s['project'])}</h1><p class=muted>Generated from .agentg/state by agentg dashboard; regenerate rather than edit.</p>
<div class="card {'alert' if decisions or problems else ''}"><b>{len(decisions)} decision(s) need input · {len(problems)} validation issue(s)</b></div>
<h2>Objectives</h2><ul>{objectives}</ul>
<h2>Decisions requiring human input</h2>{human}
<h2>Progress</h2><div class="bar">{bar}</div><div class="grid" style="margin-top:8px">{cards}</div>
<h2>Dependency flowchart</h2>{flowchart(tasks)}
<h2>Active work</h2>{active}
<h2>Waiting</h2>{waiting}
<h2>Specifications</h2>{specs}
<h2>Hypotheses</h2>{_table(["ID", "Statement", "Prediction", "Status", "Evidence", "Criteria"], hyp_rows)}
<h2>Findings and evidence</h2>{findings}
<h2>Evidence quality</h2><div class="grid">{quality_html}</div>
<p class=muted>Execution and regression evidence cannot support a hypothesis; analysis and independent checks can.</p>
<h2>Figures</h2>{figures or '<p class=muted>No figure artifacts recorded.</p>'}
<h2>Validation status</h2>{validation}
</main></body></html>
"""


def render_overview(rows):
    """rows: (name, link, summary, problem_count)."""
    table = _table(["Project", "Tasks done/total", "Active", "Eligible", "Human decisions",
                    "Hypotheses", "Validation"], [
        (f'<a href="{escape(link)}">{escape(name)}</a>',
         f"{s['tasks']['done']}/{sum(s['tasks'].values())}", str(len(s["claimed"])),
         str(len(s["eligible"])), str(len(s["human_decisions"])),
         escape(", ".join(f"{k}: {v}" for k, v in s["hypotheses"].items())),
         "✓" if not problems else f"{problems} issue(s)") for name, link, s, problems in rows])
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Research overview</title>
<style>{CSS}</style></head><body><main><h1>Research overview</h1>
<p class=muted>Generated from each project's .agentg/state.</p>{table}</main></body></html>
"""
