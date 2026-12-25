"""Adapters that read a probability from an outside platform.

An adapter is a function `fetch(ref, options) -> Quote`, registered by name. To add one,
write a module here with @source("name"), import it below, and give it a line in config.yaml.
"""

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

REGISTRY = {}


class SourceError(Exception):
    pass


@dataclass
class Quote:
    p: float | None          # probability of YES, None if there is no usable price
    url: str
    outcome: str | None = None  # yes, no or void once the platform has settled


def source(name):
    def register(fn):
        REGISTRY[name] = fn
        return fn
    return register


def get_json(url, headers=None, tries=3):
    request = urllib.request.Request(url, headers={"User-Agent": "htpf", **(headers or {})})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(request, timeout=20) as reply:
                return json.load(reply)
        except urllib.error.HTTPError as e:
            if e.code < 500 and e.code != 429 or attempt == tries - 1:
                raise SourceError(f"HTTP {e.code} from {url}") from e
        except (OSError, ValueError) as e:
            if attempt == tries - 1:
                raise SourceError(f"{url}: {e}") from e
        time.sleep(2 ** attempt)


def part(ref):
    """A reference made safe for use as one segment of a URL."""
    return urllib.parse.quote(str(ref), safe="")


def middle(bid, ask, last, widest=0.10):
    """Midpoint of a tight market, otherwise the last trade."""
    bid, ask, last = (float(x) if x not in (None, "") else None for x in (bid, ask, last))
    if bid is not None and ask is not None and 0 < ask - bid <= widest:
        return (bid + ask) / 2
    return last or None


def token(options):
    name = options.get("token_env", "")
    value = os.environ.get(name)
    if not value:
        raise SourceError(f"set {name} to use this source")
    return value


from . import kalshi, manifold, metaculus, polymarket  # noqa: F401
