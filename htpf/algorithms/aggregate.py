"""Combining several probabilities into one."""

import math
from statistics import mean, median

LOW, HIGH = 0.01, 0.99


def clip(p):
    return min(max(p, LOW), HIGH)


def logit(p):
    return math.log(p / (1 - p))


def sigmoid(x):
    return 1 / (1 + math.exp(-x)) if x >= 0 else math.exp(x) / (1 + math.exp(x))


def trimmed_mean(ps, share=0.2):
    """Mean after dropping the lowest and highest `share` of the values."""
    k = int(len(ps) * share)
    return mean(sorted(ps)[k:len(ps) - k])


def geometric_odds(ps):
    """Average in log-odds. Gives more say to forecasts near 0 or 1 than a plain mean."""
    return sigmoid(mean(logit(clip(p)) for p in ps))


def extremize(p, strength):
    """Push away from 50% (strength > 1) or towards it (strength < 1)."""
    return sigmoid(strength * logit(clip(p)))


def hedge_weights(losses, rate=0.5):
    """Weights proportional to exp(-rate * total Brier loss so far).

    With rate 0.5 and Brier loss, the weighted average never ends more than 2 ln(N) of total
    loss behind the best of N forecasters, whoever that turns out to be.
    """
    best = min(losses.values())
    raw = {k: math.exp(-rate * (v - best)) for k, v in losses.items()}
    total = sum(raw.values())
    return {k: v / total for k, v in raw.items()}


# Methods a derived forecaster can name in config.yaml. platt and hedge also need past
# results, so records.py supplies those.
SIMPLE = {"mean": mean, "median": median, "trimmed_mean": trimmed_mean,
          "geometric_odds": geometric_odds}
