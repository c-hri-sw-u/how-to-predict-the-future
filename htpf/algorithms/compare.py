"""Is one forecaster really better than another, or was it luck?"""

import math
from statistics import mean, stdev

from .scoring import brier


def cluster_gaps(rows, a, b):
    """Brier(b) - Brier(a) per cluster, over shared questions. Positive: a did better.

    Questions about the same development rise and fall together, so they count as one.
    `rows` are dicts with keys p (forecaster -> probability), y and cluster.
    """
    groups = {}
    for r in rows:
        if a in r["p"] and b in r["p"]:
            groups.setdefault(r["cluster"], []).append(
                brier(r["p"][b], r["y"]) - brier(r["p"][a], r["y"]))
    return [mean(g) for g in groups.values()]


def margin(n, sd, alpha=0.05, tuned_for=60):
    """Half-width of a 95% confidence sequence for a mean (asymptotic, normal mixture).

    An ordinary 95% interval is valid for one look at the data. A scoreboard is looked at
    every day, and sooner or later chance alone would push an ordinary interval off zero.
    This one is wide enough to hold at all times at once. `tuned_for` is the number of
    clusters at which it is tightest.
    """
    rho2 = (-2 * math.log(alpha) + math.log(-2 * math.log(alpha)) + 1) / tuned_for
    k = n * rho2 + 1
    return sd * math.sqrt(2 * k / (n * n * rho2) * math.log(math.sqrt(k) / alpha))


def compare(rows, a, b, alpha=0.05, min_clusters=20):
    """Mean gap, its margin and a verdict: a, b, 'too close to call' or 'too early'."""
    gaps = cluster_gaps(rows, a, b)
    shared = sum(a in r["p"] and b in r["p"] for r in rows)
    out = {"a": a, "b": b, "shared": shared, "clusters": len(gaps), "gap": None, "margin": None,
           "verdict": "too early"}
    if len(gaps) < 2:
        return out
    out["gap"], sd = mean(gaps), stdev(gaps)
    out["margin"] = margin(len(gaps), sd, alpha)
    if len(gaps) >= min_clusters:
        out["verdict"] = ("too close to call" if abs(out["gap"]) <= out["margin"]
                          else a if out["gap"] > 0 else b)
    return out


def clusters_needed(gap, sd, alpha=0.05):
    """How many independent developments it takes for a gap this size to show."""
    n = 2
    while margin(n, sd, alpha) > abs(gap):
        n = n + 1 if n < 1000 else int(n * 1.01) + 1
        if n > 10 ** 6:
            return None
    return n
