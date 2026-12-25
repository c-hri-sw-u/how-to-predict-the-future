"""Metaculus community prediction. ref: the post number. Needs an account token.

Ordinary tokens may get no community prediction. That is reported as an error, and the
number can then be entered by hand with `forecast --by crowd`.
"""

from . import Quote, SourceError, get_json, part, source, token


@source("metaculus")
def fetch(ref, options):
    post = get_json(f"https://www.metaculus.com/api/posts/{part(ref)}/?with_cp=true",
                    {"Authorization": f"Token {token(options)}"})
    q = post.get("question") or {}
    if q.get("type") != "binary":
        raise SourceError(f"{ref} is not a single yes/no question")
    url = f"https://www.metaculus.com/questions/{part(ref)}/"
    if q.get("resolution") is not None:
        r = str(q["resolution"]).lower()
        return Quote(None, url, r if r in ("yes", "no") else "void")
    latest = ((q.get("aggregations") or {}).get("recency_weighted") or {}).get("latest") or {}
    centers = latest.get("centers") or []
    if not centers:
        raise SourceError(f"no community prediction for {ref}; it is hidden or the token lacks access")
    return Quote(centers[0], url)
