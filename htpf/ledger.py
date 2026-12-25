"""The record itself: questions, forecasts, outcomes. Entries are added, never changed."""

import subprocess
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import mean

import yaml

FILES = {
    "questions": "ledger/questions.yaml",
    "forecasts": "ledger/forecasts.yaml",
    "auto": "ledger/forecasts.auto.yaml",  # *.auto files are written only by `sync`
    "resolutions": "ledger/resolutions.yaml",
    "auto_resolutions": "ledger/resolutions.auto.yaml",
    "reactions": "ledger/reactions.auto.yaml",
    "links": "ledger/links.yaml",
    "edges": "graph/edges.yaml",
    "scenarios": "graph/scenarios.yaml",
}
OUTCOMES = ("yes", "no", "void")
IMPORTANCE_TEST = (
    "On the check date, list the five biggest developments of the preceding month. "
    "YES if at least one of them would have differed materially in timing, size or "
    "direction had this event or trend not occurred. Judged separately by me and by a "
    "fresh AI session that is not shown the original scores. If either says no, it is NO."
)


class LedgerError(Exception):
    pass


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def as_date(value):
    return date.fromisoformat(str(value)[:10])


def as_time(value):
    return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()


def read_yaml(path):
    return yaml.safe_load(path.read_text(encoding="utf-8")) or []


def probability(p):
    if isinstance(p, bool) or not isinstance(p, (int, float)) or not 0.01 <= p <= 0.99:
        raise LedgerError(f"probability must be between 0.01 and 0.99, not {p}")
    return p


def init(root):
    root = Path(root)
    for path in FILES.values():
        target = root / path
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            who = "Written by `sync`" if ".auto." in path else "Add entries with `python -m htpf`"
            target.write_text(f"# {who}. Never edit or delete an entry.\n", encoding="utf-8")


class Book:
    def __init__(self, root, config):
        self.root, self.config = Path(root), config
        missing = [p for p in FILES.values() if not (self.root / p).exists()]
        if missing:
            raise LedgerError(f"missing {', '.join(missing)} in {self.root}; run init first")
        for name, path in FILES.items():
            setattr(self, name, read_yaml(self.root / path))

    # Reading

    def question(self, qid):
        for q in self.questions:
            if q["id"] == qid:
                return q
        raise LedgerError(f"no question {qid}")

    def resolution(self, qid):
        return next((r for r in self.all_resolutions() if r["question"] == qid), None)

    def all_resolutions(self):
        return sorted(self.resolutions + self.auto_resolutions, key=lambda r: r["at"])

    def all_forecasts(self):
        return sorted(self.forecasts + self.auto, key=lambda f: f["at"])

    def history(self, qid, by):
        return [f for f in self.all_forecasts() if f["question"] == qid and f["by"] == by]

    def candidates(self, month):
        path = self.root / "months" / month / "candidates.yaml"
        if not path.exists():
            raise LedgerError(f"no {path}; run new-month first")
        return read_yaml(path)

    # Writing

    def append(self, name, entry):
        entry = {k: v for k, v in entry.items() if v is not None}
        text = yaml.safe_dump([entry], sort_keys=False, allow_unicode=True, width=88)
        with open(self.root / FILES[name], "a", encoding="utf-8") as f:
            f.write(text)
        getattr(self, name).append(entry)
        return entry

    def next_id(self, name, prefix):
        return f"{prefix}{len(getattr(self, name)) + 1:04d}"

    def ask(self, question, criteria, deadline, kind="event", domain="general",
            event=None, condition=None, decision=None, at=None, test=None):
        at = at or now()
        if kind not in self.config["kinds"]:
            raise LedgerError(f"kind must be one of {', '.join(self.config['kinds'])}")
        if as_date(deadline) <= as_date(at):
            raise LedgerError("deadline must be in the future")
        return self.append("questions", {
            "id": self.next_id("questions", "q"), "at": at, "question": question,
            "criteria": criteria, "deadline": str(deadline), "kind": kind, "domain": domain,
            "event": event, "condition": condition, "decision": decision, "test": test})

    def market_test(self, claim, asset, direction, deadline, p, benchmark=None, domain="general",
                    event=None, at=None):
        """A view on the world, restated as an asset beating or trailing a benchmark."""
        if direction not in ("up", "down"):
            raise LedgerError("direction must be up or down")
        probability(p)
        at, benchmark = at or now(), benchmark or self.config["prices"]["benchmark"]
        verb = "beat" if direction == "up" else "trail"
        q = self.ask(
            f"Will {asset} {verb} {benchmark} by {deadline}? Because: {claim}",
            f"Adjusted closes, from the first trading day after {str(at)[:10]} (UTC) to the last "
            f"one up to the deadline. YES if {asset} returned {'more' if direction == 'up' else 'less'} "
            f"than {benchmark}. Settled automatically.",
            deadline, "market", domain, event, at=at,
            test={"asset": asset, "benchmark": benchmark, "direction": direction})
        self.forecast(q["id"], "base_rate", 0.5, at=at)
        self.forecast(q["id"], "me", p, at=at)
        return q

    def forecast(self, qid, by, p, note=None, at=None, source=None):
        """Record one probability, or the simple mean of several independent runs."""
        self.question(qid)
        who = self.config["forecasters"].get(by)
        if who is None:
            raise LedgerError(f"{by} is not a forecaster in config.yaml")
        runs = [probability(x) for x in (p if isinstance(p, (list, tuple)) else [p])]
        if self.resolution(qid):
            raise LedgerError(f"{qid} is already resolved")
        if who.get("blind") and not self.history(qid, "me"):
            raise LedgerError(f"record your own forecast on {qid} before the {by} one")
        if who.get("note") and not note:
            raise LedgerError(f"a {by} forecast needs a note: the title, their words, a link")
        return self.append("auto" if source else "forecasts", {
            "question": qid, "at": at or now(), "by": by, "p": round(mean(runs), 4),
            "runs": runs if len(runs) > 1 else None, "source": source, "note": note})

    def resolve(self, qid, outcome, source, note=None, at=None, auto=False, value=None):
        self.question(qid)
        if self.resolution(qid):
            raise LedgerError(f"{qid} is already resolved")
        if outcome not in OUTCOMES:
            raise LedgerError(f"outcome must be one of {', '.join(OUTCOMES)}")
        return self.append("auto_resolutions" if auto else "resolutions", {
            "question": qid, "at": at or now(), "outcome": outcome, "source": source,
            "value": value, "note": note})

    def link(self, qid, source, ref, invert=False, at=None):
        """Tie a question to the same question on an outside platform."""
        self.question(qid)
        if source not in self.config["sources"]:
            raise LedgerError(f"{source} is not a source in config.yaml")
        return self.append("links", {"question": qid, "at": at or now(), "source": source,
                                     "ref": str(ref), "invert": True if invert else None})

    def edge(self, cause, effect, mechanism, p_if, p_if_not, q_if, q_if_not, rival, at=None):
        for qid in (q_if, q_if_not):
            if not self.question(qid).get("condition"):
                raise LedgerError(f"{qid} has no condition")
        if q_if == q_if_not:
            raise LedgerError("an edge needs two different conditional questions")
        return self.append("edges", {
            "id": self.next_id("edges", "e"), "at": at or now(), "cause": cause,
            "effect": effect, "mechanism": mechanism, "rival": rival,
            "p_if": probability(p_if), "p_if_not": probability(p_if_not),
            "question_if": q_if, "question_if_not": q_if_not})

    def scenario_set(self, entry, at=None):
        """Register a set of competing futures and the signposts that tell them apart."""
        scenarios, signposts = entry.get("scenarios") or {}, entry.get("signposts") or []
        if not entry.get("title") or "other" not in scenarios:
            raise LedgerError("a scenario set needs a title and a scenario called 'other'")
        priors = [probability(s.get("prior")) for s in scenarios.values()]
        if abs(sum(priors) - 1) > 0.001:
            raise LedgerError(f"priors add up to {sum(priors):.3f}, not 1")
        for s in signposts:
            self.question(s["question"])
            if set(s["p"]) != set(scenarios):
                raise LedgerError(f"signpost {s['question']} needs a probability per scenario")
            for p in s["p"].values():
                probability(p)
        return self.append("scenarios", {
            "id": self.next_id("scenarios", "s"), "at": at or now(), "title": entry["title"],
            "scenarios": scenarios, "signposts": signposts})

    def register_month(self, month, at=None):
        """Turn each candidate's two importance scores into scored questions."""
        at = at or now()
        rows = self.candidates(month)
        done = {q.get("event") for q in self.questions if q["kind"] == "importance"}
        for c in rows:
            if not c.get("id") or not c.get("title"):
                raise LedgerError("every candidate needs an id and a title")
            for key in ("p_3m", "p_12m"):
                try:
                    probability(c.get(key))
                except LedgerError as e:
                    raise LedgerError(f"{c['id']}, {key}: {e}") from None
        made = 0
        for c in rows:
            if c["id"] in done:
                continue
            for key, days in (("p_3m", 91), ("p_12m", 365)):
                deadline = as_date(at) + timedelta(days=days)
                q = self.ask(f"Will '{c['title']}' still matter on {deadline}?",
                             IMPORTANCE_TEST, deadline, "importance",
                             c.get("domain") or "general", c["id"], at=at)
                self.forecast(q["id"], "me", c[key], at=at)
                made += 1
        return made

    # Checking

    def problems(self):
        out = []
        known = self.config["forecasters"]
        ids = [q.get("id") for q in self.questions]
        out += [f"duplicate question id {i}" for i in {i for i in ids if ids.count(i) > 1}]
        for q in self.questions:
            out += [f"{q.get('id')}: missing {key}" for key in
                    ("id", "at", "question", "criteria", "deadline", "kind") if not q.get(key)]
        resolved = {}
        for r in self.all_resolutions():
            if r["question"] not in ids:
                out.append(f"resolution for unknown question {r['question']}")
            if r["question"] in resolved:
                out.append(f"{r['question']} resolved twice")
            if r.get("outcome") not in OUTCOMES or not r.get("source"):
                out.append(f"{r['question']}: resolution needs an outcome and a source")
            resolved[r["question"]] = r["at"]
        mine = set()
        for f in self.all_forecasts():
            qid, by = f["question"], f.get("by")
            if qid not in ids:
                out.append(f"forecast for unknown question {qid}")
            try:
                probability(f.get("p"))
            except LedgerError as e:
                out.append(f"{qid}: {e}")
            if qid in resolved and f["at"] > resolved[qid]:
                out.append(f"{qid}: forecast made after resolution")
            if by not in known:
                out.append(f"{qid}: unknown forecaster {by}")
            elif by == "me":
                mine.add(qid)
            elif known[by].get("blind") and qid not in mine:
                out.append(f"{qid}: {by} forecast recorded before mine")
        for name in ("links", "edges"):
            keys = ("question",) if name == "links" else ("question_if", "question_if_not")
            out += [f"{name}: unknown question {e.get(k)}" for e in getattr(self, name)
                    for k in keys if e.get(k) not in ids]
        for name in FILES:
            stamps = [str(e.get("at")) for e in getattr(self, name)]
            if stamps != sorted(stamps):
                out.append(f"{name}: entries are out of time order")
        return out

    def rewritten(self, base):
        """Ledger files that are not the version at `base` plus new lines at the end."""
        def git(*args):
            return subprocess.run(["git", "-C", str(self.root), *args], capture_output=True)
        if git("rev-parse", "--verify", f"{base}^{{commit}}").returncode:
            raise LedgerError(f"cannot read git revision {base}")
        out = []
        for path in FILES.values():
            old = git("show", f"{base}:./{path}")
            if old.returncode == 0 and not (self.root / path).read_bytes().startswith(old.stdout):
                out.append(f"{path}: existing entries were changed or removed")
        return out


def new_month(root, month, template):
    datetime.strptime(month, "%Y-%m")
    folder = Path(root) / "months" / month
    if folder.exists():
        raise LedgerError(f"{folder} already exists")
    folder.mkdir(parents=True)
    for f in sorted(Path(template).iterdir()):
        text = f.read_text(encoding="utf-8").replace("YYYY-MM", month)
        (folder / f.name).write_text(text, encoding="utf-8")
    return folder
