"""Daily adjusted closing prices. Register another provider the way sources do.

Only results computed from prices are stored or published, never the prices themselves.
"""

import csv
from datetime import date, timedelta
from pathlib import Path

from .sources import SourceError, get_json, part, token

PROVIDERS = {}


def provider(name):
    def register(fn):
        PROVIDERS[name] = fn
        return fn
    return register


@provider("tiingo")
def tiingo(ticker, start, options, root):
    rows = get_json(f"https://api.tiingo.com/tiingo/daily/{part(ticker)}/prices?startDate={start}",
                    {"Authorization": f"Token {token(options)}"})
    return [(r["date"][:10], float(r["adjClose"])) for r in rows]


@provider("csv")
def from_csv(ticker, start, options, root):
    """Files named TICKER.csv with columns date and close, in the folder `path`."""
    if not ticker.replace("-", "").replace(".", "").isalnum():
        raise SourceError(f"odd ticker {ticker}")
    path = Path(root) / options.get("path", "prices") / f"{ticker}.csv"
    if not path.exists():
        raise SourceError(f"no {path}")
    with open(path, encoding="utf-8", newline="") as f:
        return [(r["date"], float(r["close"])) for r in csv.DictReader(f) if r["date"] >= start]


class Prices:
    """Fetches each ticker once per run."""

    def __init__(self, config, root):
        self.options, self.root, self.cache = config["prices"], root, {}

    def get(self, ticker, since):
        start = str(since)
        if ticker not in self.cache or self.cache[ticker][0] > start:
            rows = sorted(PROVIDERS[self.options["provider"]](
                ticker, start, self.options, self.root))
            if not rows:
                raise SourceError(f"no prices for {ticker}")
            self.cache[ticker] = (start, rows)
        return self.cache[ticker][1]


def lookback(day, trading_days=280):
    """A calendar date safely earlier than `trading_days` before `day`."""
    return date.fromisoformat(str(day)[:10]) - timedelta(days=int(trading_days * 1.5) + 10)
