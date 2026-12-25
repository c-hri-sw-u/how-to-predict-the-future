"""Has the world stopped behaving as the base rates assume?"""

from .aggregate import clip, logit, sigmoid

# Ways in which base rates can go stale: too confident, too low, too high.
ALTERNATIVES = {
    "too confident": lambda p: sigmoid(0.4 * logit(p)),
    "too low": lambda p: sigmoid(logit(p) + 1.0),
    "too high": lambda p: sigmoid(logit(p) - 1.0),
}


def watch(pairs, run_length=200):
    """Shiryaev-Roberts detector over (probability, outcome) pairs in settlement order.

    Each alternative keeps a running bet against the base rates. While the base rates are
    right, an alarm comes on average no sooner than every `run_length` questions. Returns
    (alarm positions with the leading alternative, current level as a share of the alarm).
    """
    levels = dict.fromkeys(ALTERNATIVES, 0.0)
    alarms = []
    for i, (p, y) in enumerate(pairs):
        p = clip(p)
        for name, shift in ALTERNATIVES.items():
            q = shift(p)
            levels[name] = (levels[name] + 1) * ((q if y else 1 - q) / (p if y else 1 - p))
        if sum(levels.values()) / len(levels) >= run_length:
            alarms.append((i, max(levels, key=levels.get)))
            levels = dict.fromkeys(ALTERNATIVES, 0.0)
    return alarms, sum(levels.values()) / len(levels) / run_length
