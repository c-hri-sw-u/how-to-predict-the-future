"""How good a set of forecasts was. Every function takes (probability, outcome) pairs."""

import math
from statistics import mean


def brier(p, y):
    """Squared error. 0 is perfect, 0.25 is always saying 50%."""
    return (p - y) ** 2


def log_score(p, y):
    """Surprise in bits. Punishes confident mistakes far harder than Brier."""
    return -math.log2(p if y else 1 - p)


def ranking(pairs):
    """Chance that a random YES was rated above a random NO; 0.5 is guessing.

    Depends only on the order of the forecasts, so it does not matter how words such as
    "high" were turned into numbers. None until both outcomes have occurred.
    """
    yes = [p for p, y in pairs if y]
    no = [p for p, y in pairs if not y]
    if not yes or not no:
        return None
    return sum((a > b) + 0.5 * (a == b) for a in yes for b in no) / (len(yes) * len(no))


def buckets(pairs, count=5):
    """Calibration table: (low, high, n, mean forecast, share that happened)."""
    groups = {}
    for p, y in pairs:
        groups.setdefault(min(int(p * count + 1e-9), count - 1), []).append((p, y))
    return [(i / count, (i + 1) / count, len(g), mean(p for p, _ in g), mean(y for _, y in g))
            for i, g in sorted(groups.items())]


def decompose(pairs, count=5):
    """Split the Brier score into miscalibration - discrimination + difficulty.

    `rest` is what bucketing loses; the four parts add up exactly:
    brier = miscalibration - discrimination + difficulty + rest.
    """
    n = len(pairs)
    rate = mean(y for _, y in pairs)
    table = buckets(pairs, count)
    out = {
        "brier": mean(brier(p, y) for p, y in pairs),
        "miscalibration": sum(k * (f - o) ** 2 for _, _, k, f, o in table) / n,
        "discrimination": sum(k * (o - rate) ** 2 for _, _, k, _, o in table) / n,
        "difficulty": rate * (1 - rate),
    }
    out["rest"] = (out["brier"] - out["miscalibration"] + out["discrimination"]
                   - out["difficulty"])
    return out


def time_weighted_brier(series, y, end):
    """Brier score averaged over the time each forecast stood.

    `series` is [(time, p), ...] in order and `end` the settlement time, all as numbers.
    Rewards updating early. None if there is no time to average over.
    """
    stops = [t for t, _ in series[1:]] + [end]
    spans = [(max(0, stop - t), p) for (t, p), stop in zip(series, stops)]
    total = sum(w for w, _ in spans)
    return sum(w * brier(p, y) for w, p in spans) / total if total else None
