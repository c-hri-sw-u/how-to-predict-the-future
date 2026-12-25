"""Long-range stories, kept honest by short-range signposts."""

import math


def update(priors, signposts, temper=0.5):
    """Probability of each scenario after its signposts have settled.

    `priors` maps scenario to probability. `signposts` are (p by scenario, outcome). Each
    signpost counts with weight `temper`, because signposts of one story are not independent.
    """
    logs = {s: math.log(p) for s, p in priors.items()}
    for by_scenario, happened in signposts:
        for s in logs:
            p = by_scenario[s]
            logs[s] += temper * math.log(p if happened else 1 - p)
    top = max(logs.values())
    raw = {s: math.exp(v - top) for s, v in logs.items()}
    total = sum(raw.values())
    return {s: v / total for s, v in raw.items()}


def implied(posterior, by_scenario):
    """What the scenarios together say about an open signpost. Compare it with my forecast."""
    return sum(posterior[s] * by_scenario[s] for s in posterior)
