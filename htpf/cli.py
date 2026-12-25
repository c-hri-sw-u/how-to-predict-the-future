"""Command line. Run `python -m htpf --help`."""

import argparse
import os
import sys
from datetime import date, timedelta
from pathlib import Path

import yaml

from . import analysis, site, sync
from .algorithms import baserate, compare
from .ledger import OUTCOMES, Book, LedgerError, as_date, init, new_month, read_yaml

HOME = Path(__file__).resolve().parent.parent


def load_config(root):
    """The config next to the ledger, or this repository's."""
    path = Path(root) / "config.yaml"
    return read_yaml(path if path.exists() else HOME / "config.yaml")


def brief(q):
    lines = ["Estimate the probability that this resolves YES. Work alone from public sources.",
             "Start with two reference classes and their base rates, then adjust for specifics.",
             "Do not look up prediction markets, crowd forecasts or this project's repository.",
             "Finish with one number between 0.01 and 0.99.", "",
             f"Question: {q['question']}", f"Resolution criteria: {q['criteria']}",
             f"Deadline: {q['deadline']}"]
    if q.get("condition"):
        lines.append(f"Assume this condition holds: {q['condition']}")
    return "\n".join(lines)


def fraction(text):
    hits, _, cases = text.partition("/")
    return int(hits), int(cases)


def parser(config):
    ap = argparse.ArgumentParser(prog="python -m htpf", description="A public forecasting ledger.")
    ap.add_argument("--root", default=os.environ.get("HTPF_ROOT", HOME),
                    help="folder holding the ledger (default: this repo, or $HTPF_ROOT)")
    sub = ap.add_subparsers(dest="cmd", required=True, metavar="command")

    def add(name, text, *args):
        s = sub.add_parser(name, help=text)
        for flags, kw in args:
            s.add_argument(*flags, **kw)

    def arg(*flags, **kw):
        return flags, kw

    month = arg("month", metavar="YYYY-MM")
    qid = arg("id", help="question id, such as q0001")
    add("init", "create empty ledger files, e.g. for a private ledger")
    add("new-month", "create a month folder from the template", month)
    add("register-month", "register the importance scores of a month", month)
    add("ask", "register a question", arg("question"),
        arg("--criteria", required=True, help="what counts as YES, and which source decides"),
        arg("--deadline", required=True, metavar="YYYY-MM-DD"),
        arg("--kind", choices=[k for k in config["kinds"] if k != "market"], default="event"),
        arg("--domain", default="general"),
        arg("--event", help="candidate id; questions sharing one count as one cluster"),
        arg("--condition", help="resolve void if this does not hold"),
        arg("--decision", help="what I would do differently if the number moved"))
    add("forecast", "record a probability", qid,
        arg("p", type=float, nargs="+", help="several independent runs are averaged"),
        arg("--by", choices=list(config["forecasters"]), default="me"), arg("--note"))
    add("market-test", "restate a view as an asset beating or trailing a benchmark",
        arg("claim", help="the view, and why it would show up in this price"),
        arg("asset"), arg("direction", choices=("up", "down")), arg("p", type=float),
        arg("--deadline", required=True, metavar="YYYY-MM-DD"), arg("--benchmark"),
        arg("--domain", default="general"), arg("--event"))
    add("resolve", "record an outcome", qid, arg("outcome", choices=OUTCOMES),
        arg("--source", required=True), arg("--note"))
    add("link", "tie a question to an outside platform", qid,
        arg("source", choices=list(config["sources"])), arg("ref", help="slug, ticker or number"),
        arg("--invert", action="store_true", help="their YES is our NO"))
    add("edge", "record a causal claim backed by two conditional questions",
        arg("cause"), arg("effect"), arg("--mechanism", required=True),
        arg("--rival", required=True, help="the best explanation without causation"),
        arg("--p-if", type=float, required=True), arg("--p-if-not", type=float, required=True),
        arg("--question-if", required=True), arg("--question-if-not", required=True))
    add("scenarios", "register a scenario set from a YAML file", arg("file"))
    add("base-rate", "outside view from reference classes",
        arg("classes", type=fraction, nargs="+", metavar="HITS/CASES"),
        arg("--window", type=float, help="days until the deadline"),
        arg("--observed", type=float, help="days each case was observed for"))
    add("needed", "how many developments it takes to show a gap in Brier score",
        arg("gap", type=float), arg("--sd", type=float, default=0.15))
    add("brief", "print a question for an AI, without my forecast", qid)
    add("due", "list open questions by deadline", arg("--days", type=int, default=14))
    add("sync", "pull outside probabilities and settle market tests")
    add("check", "validate the ledger",
        arg("--base", help="git revision whose entries must be unchanged"))
    add("score", "print the scoreboard")
    add("site", "build the public scoreboard", arg("--out", default="build"))
    return ap


def run(a, config):
    if a.cmd == "init":
        init(a.root)
        return f"ledger ready in {a.root}"
    if a.cmd == "new-month":
        return f"created {new_month(a.root, a.month, HOME / 'months' / '_template')}"
    if a.cmd == "base-rate":
        if bool(a.window) != bool(a.observed):
            raise LedgerError("--window and --observed go together")
        p, rows = baserate.outside_view(a.classes, a.window, a.observed)
        lines = [f"{h}/{n}: {m:.0%} (90% range {lo:.0%} to {hi:.0%})"
                 for (h, n), (m, lo, hi) in zip(a.classes, rows)]
        if baserate.spread(rows) > 0.2:
            lines.append("The classes disagree. Which one fits is the real question.")
        return "\n".join([*lines, f"combined: {p:.0%}"])
    if a.cmd == "needed":
        n = compare.clusters_needed(a.gap, a.sd, config["settings"]["alpha"])
        return f"about {n} independent developments" if n else "not in a lifetime"
    book = Book(a.root, config)
    if a.cmd == "register-month":
        return f"registered {book.register_month(a.month)} importance questions"
    if a.cmd == "ask":
        q = book.ask(a.question, a.criteria, a.deadline, a.kind, a.domain, a.event,
                     a.condition, a.decision)
        return f"{q['id']} registered"
    if a.cmd == "forecast":
        f = book.forecast(a.id, a.by, a.p, a.note)
        return f"{a.id}: {a.by} {f['p']:.0%}"
    if a.cmd == "market-test":
        q = book.market_test(a.claim, a.asset, a.direction, a.deadline, a.p, a.benchmark,
                             a.domain, a.event)
        return f"{q['id']} registered"
    if a.cmd == "resolve":
        book.resolve(a.id, a.outcome, a.source, a.note)
        return f"{a.id} resolved {a.outcome}"
    if a.cmd == "link":
        book.link(a.id, a.source, a.ref, a.invert)
        return f"{a.id} linked to {a.source}"
    if a.cmd == "edge":
        e = book.edge(a.cause, a.effect, a.mechanism, a.p_if, a.p_if_not, a.question_if,
                      a.question_if_not, a.rival)
        return f"{e['id']} registered"
    if a.cmd == "scenarios":
        return f"{book.scenario_set(read_yaml(Path(a.file)))['id']} registered"
    if a.cmd == "brief":
        return brief(book.question(a.id))
    if a.cmd == "due":
        limit = date.today() + timedelta(days=a.days)
        rows = sorted((as_date(q["deadline"]), q["id"], q["question"]) for q in book.questions
                      if not book.resolution(q["id"]) and as_date(q["deadline"]) <= limit)
        return "\n".join(f"{d} {i} {t}" for d, i, t in rows) or f"nothing due in {a.days} days"
    if a.cmd == "sync":
        return "\n".join(sync.sync(book)) or "nothing to update"
    if a.cmd == "check":
        bad = book.problems() + (book.rewritten(a.base) if a.base else [])
        if bad:
            raise LedgerError("\n".join(bad))
        return "ledger is consistent"
    if a.cmd == "site":
        return f"built {site.build(book, a.out)}"
    return analysis.as_text(analysis.analyse(book), config)


def main(argv=None):
    pre = argparse.ArgumentParser(add_help=False)
    pre.add_argument("--root", default=os.environ.get("HTPF_ROOT", HOME))
    try:
        config = load_config(pre.parse_known_args(argv)[0].root)
        print(run(parser(config).parse_args(argv), config))
    except (LedgerError, ValueError, OSError, yaml.YAMLError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0
