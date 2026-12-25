"""Learning how far to trust stated probabilities from how earlier ones turned out."""

import math

from .aggregate import clip, logit, sigmoid


def fit_platt(pairs, prior=4.0, steps=50):
    """Fit p' = sigmoid(slope * logit(p) + shift) by penalised maximum likelihood.

    slope > 1 means the source was too timid, slope < 1 too bold, shift a lean to YES or NO.
    The penalty pulls towards "leave it alone" (slope 1, shift 0), so little data changes little.
    """
    xs = [logit(clip(p)) for p, _ in pairs]
    ys = [y for _, y in pairs]

    def loss(a, b):
        total = prior / 2 * ((a - 1) ** 2 + b ** 2)
        for x, y in zip(xs, ys):
            z = a * x + b
            # log(1 + e^z) - y z, written to avoid overflow
            total += max(z, 0) - y * z + _log1p_exp(-abs(z))
        return total

    a, b = 1.0, 0.0
    current = loss(a, b)
    for _ in range(steps):
        qs = [sigmoid(a * x + b) for x in xs]
        ga = sum((q - y) * x for q, y, x in zip(qs, ys, xs)) + prior * (a - 1)
        gb = sum(q - y for q, y in zip(qs, ys)) + prior * b
        ws = [q * (1 - q) for q in qs]
        haa = sum(w * x * x for w, x in zip(ws, xs)) + prior
        hab = sum(w * x for w, x in zip(ws, xs))
        hbb = sum(ws) + prior
        det = haa * hbb - hab * hab
        da, db = (hbb * ga - hab * gb) / det, (haa * gb - hab * ga) / det
        step = 1.0
        while step > 1e-6 and (new := loss(a - step * da, b - step * db)) > current:
            step /= 2
        if step <= 1e-6:
            break
        a, b = a - step * da, b - step * db
        if current - new < 1e-10:
            break
        current = new
    return a, b


def _log1p_exp(x):
    return math.log1p(math.exp(x))


def apply_platt(p, fit):
    slope, shift = fit
    return clip(sigmoid(slope * logit(clip(p)) + shift))
