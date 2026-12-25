import json
import math
import random
from datetime import date, timedelta

import pytest
from conftest import T0, T1

from htpf import analysis, site, sources, sync
from htpf.ledger import LedgerError

LATER = date(2027, 1, 20)


@pytest.fixture
def replies(monkeypatch):
    out = {}

    def get_json(url, headers=None, tries=3):
        for key, value in out.items():
            if key in url:
                if isinstance(value, Exception):
                    raise value
                return value
        raise AssertionError(url)
    for name in ("polymarket", "kalshi", "manifold", "metaculus"):
        monkeypatch.setattr(f"htpf.sources.{name}.get_json", get_json)
    monkeypatch.setenv("METACULUS_TOKEN", "t")
    return out


POLY = {"outcomes": '["Yes", "No"]', "outcomePrices": '["0.30", "0.70"]', "bestBid": 0.32,
        "bestAsk": 0.34, "closed": False}
META = {"question": {"type": "binary", "resolution": None, "aggregations": {
    "recency_weighted": {"latest": {"centers": [0.81]}}}}}


@pytest.mark.parametrize("name, reply, p, outcome", [
    ("polymarket", POLY, 0.33, None),
    ("polymarket", {**POLY, "bestAsk": 0.60}, 0.30, None),
    ("polymarket", {**POLY, "outcomes": '["No", "Yes"]'}, 0.70, None),
    ("polymarket", {**POLY, "closed": True, "umaResolutionStatus": "resolved",
                    "outcomePrices": '["1", "0"]'}, None, "yes"),
    ("polymarket", {**POLY, "closed": True, "umaResolutionStatus": "proposed"}, None, None),
    ("kalshi", {"market": {"status": "active", "yes_bid_dollars": "0.5500",
                           "yes_ask_dollars": "0.5700", "last_price_dollars": "0.1"}}, 0.56, None),
    ("kalshi", {"market": {"status": "finalized", "result": "no"}}, None, "no"),
    ("kalshi", {"market": {"status": "closed", "result": ""}}, None, None),
    ("manifold", {"outcomeType": "BINARY", "isResolved": False, "probability": 0.4}, 0.4, None),
    ("manifold", {"outcomeType": "BINARY", "isResolved": True, "resolution": "MKT"}, None, "void"),
    ("metaculus", META, 0.81, None),
])
def test_adapters(replies, name, reply, p, outcome):
    replies["http"] = reply
    quote = sources.REGISTRY[name]("ref", {"token_env": "METACULUS_TOKEN"})
    assert quote.p == (None if p is None else pytest.approx(p)) and quote.outcome == outcome


def test_every_source_in_the_config_has_an_adapter(book):
    assert set(book.config["sources"]) <= set(sources.REGISTRY)


def test_sync_waits_for_me_records_moves_and_survives_failures(book, ask, replies):
    a, b, c = ask(), ask(), ask()
    book.link(a, "polymarket", "rain", at=T0)
    book.link(b, "manifold", "rain", invert=True, at=T0)
    book.link(c, "metaculus", "9", at=T0)
    replies.update({"polymarket": POLY, "metaculus": sources.SourceError("down"), "manifold": {
        "outcomeType": "BINARY", "isResolved": False, "probability": 0.4}})
    assert all("not in yet" in m for m in sync.sync(book, LATER))
    for q in (a, b, c):
        book.forecast(q, "me", 0.5, at=T0)
    log = sync.sync(book, LATER)
    assert any("down" in m for m in log)
    assert [(f["by"], f["p"]) for f in book.auto] == [("market", 0.33), ("crowd", 0.6)]
    assert book.problems() == []
    replies["polymarket"] = {**POLY, "bestBid": 0.36, "bestAsk": 0.38}
    sync.sync(book, LATER)
    assert len(book.auto) == 2
    replies["polymarket"] = {**POLY, "bestBid": 0.50, "bestAsk": 0.52}
    sync.sync(book, LATER)
    assert book.auto[-1]["p"] == 0.51


def test_sync_reports_but_does_not_copy_a_platform_settlement(book, ask, replies):
    q = ask()
    book.link(q, "manifold", "rain", invert=True, at=T0)
    book.forecast(q, "me", 0.5, at=T0)
    replies["manifold"] = {"outcomeType": "BINARY", "isResolved": True, "resolution": "YES"}
    (line,) = sync.sync(book, LATER)
    assert "settled no" in line and book.resolution(q) is None


def write_prices(root, name, drift, start=date(2025, 6, 2), days=900, jump=None, seed=1):
    (root / "prices").mkdir(exist_ok=True)
    rng, value, rows = random.Random(seed), 100.0, ["date,close"]
    for i in range(days):
        d = start + timedelta(i)
        if d.weekday() < 5:
            value *= math.exp(rng.gauss(drift, 0.008) + (0.2 if d == jump else 0))
            rows.append(f"{d},{value:.4f}")
    (root / "prices" / f"{name}.csv").write_text("\n".join(rows))


def test_market_tests_settle_themselves(book):
    write_prices(book.root, "SPY", 0.0)
    write_prices(book.root, "NVDA", 0.01, seed=2)
    up = book.market_test("Demand", "NVDA", "up", "2027-03-31", 0.7, at=T0)["id"]
    down = book.market_test("Glut", "NVDA", "down", "2027-03-31", 0.6, at=T0)["id"]
    gone = book.market_test("Typo", "NOPE", "up", "2027-03-31", 0.6, at=T0)["id"]
    assert not any("against" in m for m in sync.sync(book, date(2027, 4, 1)))
    log = sync.sync(book, date(2027, 4, 2))
    assert book.resolution(up)["outcome"] == "yes" and book.resolution(down)["outcome"] == "no"
    assert book.resolution(gone) is None and any("NOPE" in m for m in log)
    a = analysis.analyse(book)
    assert a["settled"] == 0  # kept apart from the main record
    assert a["market_tests"]["hit_rate"] == 0.5 and a["market_tests"]["mean_gain"] == pytest.approx(0)
    assert sync.sync(book, date(2027, 4, 3)) == [m for m in log if "NOPE" in m]


def test_a_delisted_asset_is_not_settled_on_an_old_price(book):
    write_prices(book.root, "SPY", 0.0)
    write_prices(book.root, "GONE", 0.0, days=620)
    q = book.market_test("x", "GONE", "up", "2027-03-31", 0.6, at=T0)["id"]
    assert "stop before" in " ".join(sync.sync(book, date(2027, 4, 5)))
    assert book.resolution(q) is None


def test_market_test_checks_everything_before_writing(book):
    with pytest.raises(LedgerError):
        book.market_test("x", "NVDA", "up", "2027-03-31", 1.0, at=T0)
    assert book.questions == []


def month(book, text):
    folder = book.root / "months" / "2027-01"
    folder.mkdir(parents=True)
    (folder / "candidates.yaml").write_text(text, encoding="utf-8")


def test_reactions_separate_foresight_from_hindsight(book):
    write_prices(book.root, "SPY", 0.0)
    write_prices(book.root, "NVDA", 0.0, jump=date(2027, 1, 14), seed=2)
    month(book, "- {id: early, title: Early, p_3m: 0.7, asset: NVDA, noticed: 2027-01-05,"
                " happened: 2027-01-14}\n"
                "- {id: late, title: Late, p_3m: 0.9, asset: NVDA, noticed: 2027-01-15,"
                " happened: 2027-01-14}\n")
    sync.sync(book, date(2027, 1, 18))
    assert book.reactions == []
    sync.sync(book, date(2027, 1, 25))
    r = analysis.analyse(book)["reactions"]
    assert len(r["rows"]) == 2 and all(x["rarity"] < 0.05 for x in r["rows"])
    assert (r["ahead"], r["unusual"]) == (1, 1)


def test_selection_compares_picked_with_passed_over(book):
    month(book, "- {id: a, title: A, selected: true, p_3m: 0.7, p_12m: 0.4,"
                " noticed: 2027-01-05, mainstream: 2027-01-25}\n"
                "- {id: b, title: B, selected: false, p_3m: 0.2, p_12m: 0.1}\n")
    book.register_month("2027-01", at=T0)
    book.resolve("q0001", "yes", "check", at=T1)
    book.resolve("q0003", "no", "check", at=T1)
    s = analysis.analyse(book)["selection"]
    assert s["rates"]["3 months, picked"] == {"rate": 1, "n": 1}
    assert s["rates"]["3 months, passed over"] == {"rate": 0, "n": 1}
    assert s["lead_days"] == 20


def test_first_forecast_counts_and_void_does_not(book, ask):
    a, b = ask(), ask()
    for q in (a, b):
        book.forecast(q, "me", 0.6, at=T0)
    book.forecast(a, "ai", 0.8, at=T0)
    book.forecast(a, "me", 0.99, at=T0)
    book.resolve(a, "yes", "log", at=T1)
    book.resolve(b, "void", "log", at=T1)
    (row,) = analysis.settled(book)
    assert row["p"]["me"] == 0.6 and row["p"]["me+ai"] == pytest.approx(0.7)
    assert "ai_calibrated" not in row["p"]


def test_learned_forecasts_use_only_the_past(book):
    """Recalibrated values may not change when later results are added."""
    rng = random.Random(4)

    def add(i):
        at = f"{date(2027, 1, 1) + timedelta(i)}T00:00:00Z"
        q = book.ask(f"Q{i}", "c", "2028-06-01", at=at)["id"]
        p = rng.uniform(0.1, 0.9)
        for by in ("me", "ai"):
            book.forecast(q, by, round(0.5 + (p - 0.5) / 2, 3), at=at)
        book.resolve(q, "yes" if rng.random() < p else "no", "s", at=at.replace("T00", "T12"))
    for i in range(70):
        add(i)
    before = {r["q"]["id"]: r["p"].get("ai_calibrated") for r in analysis.settled(book)}
    assert sum(v is not None for v in before.values()) == 20
    for i in range(70, 90):
        add(i)
    after = {r["q"]["id"]: r["p"].get("ai_calibrated") for r in analysis.settled(book)}
    assert all(after[k] == v for k, v in before.items())


def test_site_builds_empty_and_escapes(book, ask, tmp_path):
    site.build(book, tmp_path / "out")
    q = book.ask("<script>alert(1)</script>", 'a "quoted" rule', "2027-02-01", at=T0)["id"]
    book.forecast(q, "me", 0.5, at=T0)
    html = site.build(book, tmp_path / "out").read_text()
    assert "<script>alert" not in html and "&lt;script&gt;alert" in html
    assert json.loads((tmp_path / "out" / "data.json").read_text())["questions"][0]["id"] == q
