"""Polymarket. ref: the market slug (not the event slug)."""

import json

from . import Quote, SourceError, get_json, middle, part, source


def listed(value):
    """The API sends these lists as JSON inside a string."""
    return json.loads(value) if isinstance(value, str) else value or []


@source("polymarket")
def fetch(ref, options):
    m = get_json(f"https://gamma-api.polymarket.com/markets/slug/{part(ref)}")
    names = [str(n).lower() for n in listed(m.get("outcomes"))]
    if sorted(names) != ["no", "yes"]:
        raise SourceError(f"{ref} is not a yes/no market")
    yes = names.index("yes")
    prices = listed(m.get("outcomePrices"))
    price = float(prices[yes]) if len(prices) == 2 else None
    url = f"https://polymarket.com/market/{part(ref)}"
    if m.get("closed"):
        settled = m.get("umaResolutionStatus") == "resolved" and price is not None
        outcome = None
        if settled:
            outcome = "yes" if price >= 0.99 else "no" if price <= 0.01 else "void"
        return Quote(None, url, outcome)
    # The order book quotes the first outcome.
    p = middle(m.get("bestBid"), m.get("bestAsk"), price if yes == 0 else None)
    return Quote(p if yes == 0 else price, url)
