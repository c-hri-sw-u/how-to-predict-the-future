"""The outside view: what usually happens in cases like this one."""

import random

from .aggregate import geometric_odds


def rate(hits, cases, draws=20000):
    """Estimate and 90% range from `hits` out of `cases`, with a Jeffreys prior.

    Zero out of ten becomes about 5%, not 0%.
    """
    if not 0 <= hits <= cases or cases == 0:
        raise ValueError("hits must lie between 0 and cases, and cases must be positive")
    a, b = hits + 0.5, cases - hits + 0.5
    rng = random.Random(0)
    sample = sorted(rng.betavariate(a, b) for _ in range(draws))
    return a / (a + b), sample[int(0.05 * draws)], sample[int(0.95 * draws)]


def rescale(p, window, observed):
    """Turn "p within `observed` days" into "within `window` days", at a constant hazard."""
    return 1 - (1 - p) ** (window / observed)


def outside_view(classes, window=None, observed=None):
    """Combine reference classes given as (hits, cases). Returns (estimate, per class)."""
    rows = [rate(h, n) for h, n in classes]
    if window and observed:
        rows = [tuple(rescale(x, window, observed) for x in r) for r in rows]
    return geometric_odds([r[0] for r in rows]), rows


def spread(rows):
    """Largest gap between classes. Large means the choice of class is the real question."""
    points = [r[0] for r in rows]
    return max(points) - min(points) if len(points) > 1 else 0.0
