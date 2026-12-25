"""What a financial market made of an event, and whether a stated view paid off."""

import math
from statistics import mean, stdev


def log_returns(prices):
    """[(date, price), ...] in date order -> {date: log return}."""
    return {d1: math.log(p1 / p0) for (_, p0), (d1, p1) in zip(prices, prices[1:])}


def event_study(asset, benchmark, day, before=1, after=3, estimation=250, gap=10):
    """Abnormal return of `asset` around `day`, beyond what `benchmark` explains.

    Fits return = alpha + beta * benchmark on `estimation` trading days that end `gap` days
    before the window, then adds up the unexplained part over the window. `rarity` is how
    often a stretch of equal length moved at least as much in the estimation period, with no
    event. It needs no bell curve, which matters because market returns have fat tails.
    Prices are [(ISO date, adjusted close), ...]. Raises ValueError if data are missing.
    """
    ra, rb = log_returns(asset), log_returns(benchmark)
    days = sorted(ra.keys() & rb.keys())
    at = next((i for i, d in enumerate(days) if d >= day), None)
    if at is None or at + after >= len(days):
        raise ValueError("the window has not finished trading yet")
    first = at - before
    fit = days[max(0, first - gap - estimation):max(0, first - gap)]
    if len(fit) < 100:
        raise ValueError("fewer than 100 trading days before the event")
    xs, ys = [rb[d] for d in fit], [ra[d] for d in fit]
    mx, my = mean(xs), mean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    beta = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx if sxx else 0.0
    alpha = my - beta * mx
    length = before + after + 1
    move = sum(ra[d] - alpha - beta * rb[d] for d in days[first:at + after + 1])
    noise = [y - alpha - beta * x for x, y in zip(xs, ys)]
    quiet = [sum(noise[i:i + length]) for i in range(len(noise) - length + 1)]
    rarity = (1 + sum(abs(q) >= abs(move) for q in quiet)) / (1 + len(quiet))
    return {"move": math.exp(move) - 1, "beta": beta, "rarity": rarity,
            "z": move / (stdev(noise) * math.sqrt(length)) if stdev(noise) else 0.0}


def relative_return(asset, benchmark, start, end):
    """Log return of `asset` over `benchmark`, from the first close after `start` to the
    last close up to `end`. Both must have traded on the two days used."""
    a, b = dict(asset), dict(benchmark)
    days = sorted(d for d in a.keys() & b.keys() if start < d <= end)
    if len(days) < 2:
        raise ValueError("no prices in the period")
    first, last = days[0], days[-1]
    return math.log(a[last] / a[first]) - math.log(b[last] / b[first])
