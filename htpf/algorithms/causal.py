"""Testing causal claims by pooling the bets they imply."""

import math


def evidence(claims):
    """Log-odds for a mechanism against "the cause changes nothing".

    `claims` are (p_if, p_if_not, held, happened) for each settled case: `held` says whether
    the cause occurred, `happened` whether the effect did. The null gives both branches the
    midpoint, so a claim earns evidence only for the difference it asserts.
    """
    total = 0.0
    for p_if, p_if_not, held, happened in claims:
        claim, null = (p_if if held else p_if_not), (p_if + p_if_not) / 2
        total += math.log((claim if happened else 1 - claim) / (null if happened else 1 - null))
    return total


def verdict(log_odds, odds=10):
    bar = math.log(odds)
    return "supported" if log_odds >= bar else "retire" if log_odds <= -bar else "undecided"
