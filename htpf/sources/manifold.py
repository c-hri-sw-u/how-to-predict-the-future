"""Manifold (play money, so it counts as a crowd). ref: the slug after the user name."""

from . import Quote, SourceError, get_json, part, source


@source("manifold")
def fetch(ref, options):
    m = get_json(f"https://api.manifold.markets/v0/slug/{part(ref)}")
    if m.get("outcomeType") != "BINARY":
        raise SourceError(f"{ref} is not a yes/no market")
    url = m.get("url") or f"https://manifold.markets/market/{part(ref)}"
    if m.get("isResolved"):
        return Quote(None, url, {"YES": "yes", "NO": "no"}.get(m.get("resolution"), "void"))
    return Quote(m.get("probability"), url)
