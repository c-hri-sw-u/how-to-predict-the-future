"""Builds the public scoreboard: one page and its data, with no outside dependencies."""

import json
from html import escape
from pathlib import Path

from .analysis import analyse, names
from .ledger import now

STYLE = """
:root{color-scheme:light dark;--page:#f9f9f9;--card:#fff;--ink:#191919;--soft:#666;--grid:#e7e7e7;
--axis:#c2c2c2;--mark:#257de0}
@media(prefers-color-scheme:dark){:root{--page:#0b0b0b;--card:#191919;--ink:#efefef;--soft:#9c9c9c;
--grid:#303030;--axis:#474747;--mark:#338ced}}
*{box-sizing:border-box}
body{margin:0;background:var(--page);color:var(--ink);font:16px/1.55 system-ui,-apple-system,
"Segoe UI",sans-serif}
main{max-width:960px;margin:0 auto;padding:48px 16px 64px}
h1{font-size:30px;line-height:1.2;margin:0 0 8px;text-wrap:balance}
h2{font-size:20px;margin:48px 0 4px}
p{max-width:68ch;margin:4px 0 12px}.soft{color:var(--soft)}
.card{background:var(--card);border-radius:8px;padding:16px;overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:14px}
th{text-align:left;color:var(--soft);font-weight:500}
th,td{padding:8px 12px 8px 0;border-bottom:1px solid var(--grid);vertical-align:top}
tr:last-child td{border-bottom:0}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.panels{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px}
svg{display:block;width:100%;height:auto}svg text{fill:var(--soft);font-size:12px}
svg .name{fill:var(--ink);font-size:13px}
a{color:inherit}[data-tip]:focus{outline:2px solid var(--mark)}
#tip{position:fixed;pointer-events:none;background:var(--ink);color:var(--page);padding:6px 10px;
border-radius:6px;font-size:13px;max-width:280px;opacity:0}
"""
SCRIPT = """
const tip=document.getElementById('tip');
const show=(el,x,y)=>{tip.textContent=el.dataset.tip;tip.style.opacity=1;
tip.style.left=Math.min(x+12,innerWidth-tip.offsetWidth-8)+'px';tip.style.top=(y+14)+'px'};
document.querySelectorAll('[data-tip]').forEach(el=>{
el.addEventListener('pointermove',e=>show(el,e.clientX,e.clientY));
el.addEventListener('focus',()=>{const r=el.getBoundingClientRect();show(el,r.left,r.bottom)});
for(const off of ['pointerleave','blur'])el.addEventListener(off,()=>tip.style.opacity=0)});
"""


def table(head, rows, numeric=()):
    def cell(tag, i, text):
        return f"<{tag}{' class=n' if i in numeric else ''}>{text}</{tag}>"
    out = "".join(cell("th", i, escape(h)) for i, h in enumerate(head))
    body = "".join("<tr>" + "".join(cell("td", i, c) for i, c in enumerate(r)) + "</tr>"
                   for r in rows)
    return f'<div class=card><table><thead><tr>{out}</tr></thead><tbody>{body}</tbody></table></div>'


def verdict(c, label):
    return f"{label[c['verdict']]} ahead" if c["verdict"] in label else c["verdict"]


def forest(comparisons, label):
    """Gap in Brier score with its margin, one row per opponent."""
    shown = [c for c in comparisons if c["gap"] is not None]
    if not shown:
        return ""
    reach = max(max(abs(c["gap"]) + c["margin"] for c in shown), 0.02) * 1.05
    left, right, top = 250, 610, 44

    def x(v):
        return left + (v + reach) / (2 * reach) * (right - left)
    parts = [f'<text x="{left}" y="18">first is worse</text>'
             f'<text x="{right}" y="18" text-anchor="end">first is better</text>',
             f'<line x1="{x(0):.1f}" x2="{x(0):.1f}" y1="26" y2="{top + 36 * len(shown) - 12}" '
             'stroke="var(--axis)"/>']
    for i, c in enumerate(shown):
        y = top + 36 * i
        name = f"{label[c['a']]} vs {label[c['b']]}"
        text = (f"{name}: gap {c['gap']:+.3f} ± {c['margin']:.3f} on {c['shared']} questions. "
                f"{verdict(c, label).capitalize()}")
        lo, hi = x(c["gap"] - c["margin"]), x(c["gap"] + c["margin"])
        parts.append(
            f'<g tabindex="0" data-tip="{escape(text)}"><rect x="0" y="{y - 16}" width="760" '
            f'height="32" fill="transparent"/><text class="name" x="0" y="{y + 4}">{escape(name)}'
            f'</text><line x1="{lo:.1f}" x2="{hi:.1f}" y1="{y}" y2="{y}" stroke="var(--mark)" '
            f'stroke-width="2"/><circle cx="{x(c["gap"]):.1f}" cy="{y}" r="5" fill="var(--mark)" '
            f'stroke="var(--card)" stroke-width="2"/><text x="760" y="{y + 4}" text-anchor="end">'
            f'{escape(verdict(c, label))}</text></g>')
    height = top + 36 * len(shown)
    return (f'<div class=card><svg viewBox="0 0 760 {height}" style="min-width:620px" '
            f'role="group" aria-label="Head to head results">{"".join(parts)}</svg></div>')


def calibration(board):
    """One panel per forecaster: what was said against what happened."""
    panels = []
    for s in [s for s in board if s["by"] in ("team", "me", "ai")]:
        def at(v):
            return 36 + v * 200

        def down(v):
            return 224 - v * 200
        marks = [f'<line x1="{at(v)}" x2="{at(v)}" y1="24" y2="224" stroke="var(--grid)"/>'
                 f'<line x1="36" x2="236" y1="{down(v)}" y2="{down(v)}" stroke="var(--grid)"/>'
                 f'<text x="{at(v)}" y="240" text-anchor="middle">{v:.0%}</text>'
                 f'<text x="30" y="{down(v) + 4}" text-anchor="end">{v:.0%}</text>'
                 for v in (0, 0.5, 1)]
        marks.append(f'<line x1="{at(0)}" y1="{down(0)}" x2="{at(1)}" y2="{down(1)}" '
                     'stroke="var(--soft)" stroke-width="1.5" stroke-dasharray="6 4"/>')
        for _, _, n, p, y in s["calibration"]:
            size = min(4 + n ** 0.5, 12)
            marks.append(
                f'<g tabindex="0" data-tip="Said {p:.0%}, happened {y:.0%}, {n} questions">'
                f'<circle cx="{at(p):.1f}" cy="{down(y):.1f}" r="14" fill="transparent"/>'
                f'<circle cx="{at(p):.1f}" cy="{down(y):.1f}" r="{size:.1f}" fill="var(--mark)" '
                'stroke="var(--card)" stroke-width="2"/></g>')
        panels.append(f'<div class=card><strong>{escape(s["label"])}</strong>'
                      f'<svg viewBox="0 0 250 262" role="group" aria-label="Calibration of '
                      f'{escape(s["label"])}">{"".join(marks)}<text x="136" y="258" '
                      'text-anchor="middle">said</text></svg></div>')
    return f'<div class=panels>{"".join(panels)}</div>'


def page(book, a, stamp):
    config, label = book.config, names(book.config)
    latest = {(f["question"], f["by"]): f["p"] for f in book.all_forecasts()}
    shown = [by for by in ("team", "me", "ai", "market", "crowd")]

    def numbers(q):
        return [f"{latest[q['id'], by]:.0%}" if (q["id"], by) in latest else "" for by in shown]
    openq, closed = [], []
    for q in sorted(book.questions, key=lambda q: str(q["deadline"])):
        r = book.resolution(q["id"])
        first = f'<span title="{escape(q["criteria"])}">{escape(q["question"])}</span>'
        if r:
            closed.append([escape(q["id"]), first, *numbers(q), escape(r["outcome"])])
        else:
            openq.append([escape(q["id"]), first, *numbers(q), escape(str(q["deadline"]))])
    n = a["settled"]
    lead = ("No question has settled yet. Everything below was registered in advance."
            if not n else f"{n} questions about the world have settled so far.")
    out = [f"<h1>{escape(config['title'])}</h1>",
           f"<p>Forecasts about {escape(config['beat'])}, registered in advance and scored against "
           "markets, crowds and think tanks. "
           f"{lead}</p><p class=soft>Updated {stamp[:10]}. "
           '<a href="data.json">All data</a></p>']
    if a["world"]:
        chart = forest(a["comparisons"], label)
        if chart:
            out.append("<h2>Head to head</h2><p class=soft>Difference in Brier score on shared "
                       "questions. The bar stays valid however often you look. A verdict needs "
                       f"{config['settings']['min_clusters']} separate developments.</p>" + chart)
        out.append("<h2>Scores</h2><p class=soft>Brier: 0 is perfect, 0.25 is always saying 50%. "
                   "Ranking: 1 is perfect, 0.5 is guessing. Forecasters answered different "
                   "questions, so compare them above, not here.</p>")
        out.append(table(["Forecaster", "Settled", "Brier", "Ranking", "Miscalibration"], [
            [escape(s["label"]), str(s["n"]), f"{s['brier']:.3f}",
             "" if s["ranking"] is None else f"{s['ranking']:.2f}", f"{s['miscalibration']:.3f}"]
            for s in a["world"]], (1, 2, 3, 4)))
        if any(s["by"] in ("team", "me", "ai") for s in a["world"]):
            out.append("<h2>Calibration</h2><p class=soft>Of the things given 70%, about 70% "
                       "should happen. On the dashed line is perfect; larger dots hold more "
                       "questions.</p>" + calibration(a["world"]))
    m = a["market_tests"]
    if m:
        spread = f" ± {m['margin']:.1%}" if m["margin"] is not None else ""
        out.append(f"<h2>Market tests</h2><p>{m['n']} views were restated as an asset beating or "
                   f"trailing its benchmark. {m['hit_rate']:.0%} were right, with a mean gain of "
                   f"{m['mean_gain']:+.1%}{spread} on paper. Not investment advice.</p>")
    if a["reactions"]["rows"]:
        out.append("<h2>Market reactions</h2><p class=soft>Move beyond what the benchmark explains, "
                   "and how often an ordinary stretch of the same length moved as much.</p>")
        out.append(table(["Development", "Asset", "Move", "Rarity", "Listed in advance"], [
            [escape(r["title"]), escape(r["asset"]), f"{r['move']:+.1%}", f"{r['rarity']:.0%}",
             "yes" if r["ahead"] else "no"] for r in a["reactions"]["rows"]], (2, 3)))
    if a["mechanisms"]:
        out.append("<h2>Causal claims</h2>" + table(["Mechanism", "Cases settled", "Verdict"], [
            [escape(x["mechanism"]), str(x["tests"]), x["verdict"]] for x in a["mechanisms"]], (1,)))
    for s in a["scenarios"]:
        out.append(f"<h2>{escape(s['title'])}</h2>" + table(["Scenario", "Start", "Now"], [
            [escape(k), f"{s['prior'][k]:.0%}", f"{v:.0%}"] for k, v in s["now"].items()], (1, 2)))
    heads = ["Id", "Question", *[label[by] for by in shown]]
    digits = tuple(range(2, 2 + len(shown)))
    for title, rows, last in (("Open", openq, "Settles by"), ("Settled", closed, "Outcome")):
        if rows:
            out.append(f"<h2>{title}</h2>" + table([*heads, last], rows, digits))
    return ("<!doctype html><html lang=en><head><meta charset=utf-8>"
            '<meta name=viewport content="width=device-width,initial-scale=1">'
            f"<title>{escape(config['title'])}</title><style>{STYLE}</style></head><body><main>"
            f"{''.join(out)}</main><div id=tip role=status></div><script>{SCRIPT}</script>"
            "</body></html>")


def build(book, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    stamp, a = now(), analyse(book)
    data = {"updated": stamp, "scoreboard": a, "questions": book.questions,
            "forecasts": book.all_forecasts(), "resolutions": book.all_resolutions(),
            "edges": book.edges, "scenarios": book.scenarios}
    (out / "data.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    (out / "index.html").write_text(page(book, a, stamp), encoding="utf-8")
    return out / "index.html"
