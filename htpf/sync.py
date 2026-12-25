"""Pulls outside probabilities and market prices. Runs daily, or by hand."""

from datetime import date, timedelta

from . import sources
from .algorithms.aggregate import clip
from .algorithms.event_study import event_study, relative_return
from .ledger import LedgerError, as_date, now, read_yaml
from .prices import Prices, lookback


def sync(book, today=None):
    """Returns messages. A source that fails is reported and never stops the others."""
    today = today or date.today()
    prices = Prices(book.config, book.root)
    return (outside_numbers(book, today) + market_tests(book, today, prices)
            + market_reactions(book, today, prices))


FAILURES = (sources.SourceError, LedgerError, KeyError, TypeError, ValueError, AttributeError)


def market_tests(book, today, prices):
    """Settle views on assets from prices, two days after the deadline."""
    log = []
    for q in book.questions:
        t = q.get("test")
        if not t or book.resolution(q["id"]) or as_date(q["deadline"]) + timedelta(2) > today:
            continue
        try:
            series = [prices.get(t[k], as_date(q["at"])) for k in ("asset", "benchmark")]
            # A delisted or stale series must not settle on an old price.
            if any(as_date(s[-1][0]) < as_date(q["deadline"]) - timedelta(5) for s in series):
                raise ValueError("prices stop before the deadline; settle by hand")
            gain = relative_return(*series, str(q["at"])[:10], str(q["deadline"]))
            won = gain > 0 if t["direction"] == "up" else gain < 0
            book.resolve(q["id"], "yes" if won else "no",
                         f"{book.config['prices']['provider']} adjusted closes", auto=True,
                         value=round(gain, 6))
            log.append(f"{q['id']}: {t['asset']} against {t['benchmark']} {gain:+.1%}")
        except FAILURES as e:
            log.append(f"{q['id']}: market test failed: {type(e).__name__}: {e}")
    return log


def market_reactions(book, today, prices):
    """Event studies for candidates that name an asset and the day it happened."""
    log = []
    done = {r["event"] for r in book.reactions}
    for path in sorted(book.root.glob("months/2*/candidates.yaml")):
        for c in read_yaml(path):
            if not c.get("asset") or not c.get("happened") or c["id"] in done:
                continue
            if as_date(c["happened"]) + timedelta(8) > today:
                continue
            try:
                since = lookback(c["happened"])
                bench = c.get("benchmark") or book.config["prices"]["benchmark"]
                r = event_study(prices.get(c["asset"], since), prices.get(bench, since),
                                str(c["happened"]))
                book.append("reactions", {
                    "at": now(), "event": c["id"], "asset": c["asset"], "benchmark": bench,
                    "day": str(c["happened"]), **{k: round(v, 4) for k, v in r.items()}})
                log.append(f"{c['id']}: {c['asset']} moved {r['move']:+.1%}, "
                           f"rarity {r['rarity']:.0%}")
            except FAILURES as e:
                log.append(f"{c['id']}: event study failed: {type(e).__name__}: {e}")
    return log


def outside_numbers(book, today):
    log = []
    for link in book.links:
        qid, name = link["question"], link["source"]
        q = book.question(qid)
        if book.resolution(qid):
            continue
        if not book.history(qid, "me"):
            log.append(f"{qid}: skipped {name}, my own forecast is not in yet")
            continue
        options = book.config["sources"][name]
        try:
            quote = sources.REGISTRY[name](link["ref"], options)
        except FAILURES as e:
            log.append(f"{qid}: {name} failed: {type(e).__name__}: {e}")
            continue
        flip = link.get("invert")
        if quote.outcome:
            outcome = {"yes": "no", "no": "yes"}.get(quote.outcome, quote.outcome) if flip \
                else quote.outcome
            log.append(f"{qid}: {name} settled {outcome}. Check our criteria, then resolve: "
                       f"{quote.url}")
            continue
        if quote.p is None or as_date(q["deadline"]) < today:
            continue
        p = round(clip(1 - quote.p if flip else quote.p), 4)
        by = options["as"]
        before = [f for f in book.history(qid, by) if f.get("source") == name]
        if before and abs(before[-1]["p"] - p) < book.config["record_move"]:
            continue
        try:
            book.forecast(qid, by, p, note=quote.url, source=name)
            log.append(f"{qid}: {name} {p:.0%}")
        except LedgerError as e:
            log.append(f"{qid}: {name} refused: {e}")
    return log
