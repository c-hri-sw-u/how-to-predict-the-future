"""Kalshi. ref: the market ticker."""

from . import Quote, get_json, middle, part, source


@source("kalshi")
def fetch(ref, options):
    m = get_json(f"https://api.elections.kalshi.com/trade-api/v2/markets/{part(ref)}")["market"]
    url = f"https://kalshi.com/markets/{part(ref)}"
    if m.get("status") != "active":
        final = m.get("status") == "finalized" and m.get("result") in ("yes", "no")
        return Quote(None, url, m["result"] if final else None)
    return Quote(middle(m.get("yes_bid_dollars"), m.get("yes_ask_dollars"),
                        m.get("last_price_dollars")), url)
