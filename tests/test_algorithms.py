"""Hand-checked cases, and simulations with a known truth the algorithms must recover."""

import math
import random
from statistics import mean

import pytest

from htpf.algorithms import (aggregate, baserate, breaks, calibrate, causal, compare,
                             event_study, scenario, scoring)


def world(rng, n):
    return [(p, int(rng.random() < p)) for p in (rng.uniform(0.03, 0.97) for _ in range(n))]


def test_scores_by_hand():
    assert scoring.brier(0.6, 1) == pytest.approx(0.16)
    assert scoring.log_score(0.5, 0) == 1
    assert scoring.ranking([(0.9, 1), (0.6, 0), (0.6, 1), (0.3, 0)]) == pytest.approx(3.5 / 4)
    assert scoring.ranking([(0.9, 1)]) is None
    assert scoring.time_weighted_brier([(0, 0.5), (3, 1.0)], 1, 4) == pytest.approx(0.75 * 0.25)
    assert scoring.time_weighted_brier([(4, 0.5)], 1, 4) is None


def test_brier_parts_add_up():
    pairs = world(random.Random(1), 300)
    d = scoring.decompose(pairs)
    assert d["brier"] == pytest.approx(
        d["miscalibration"] - d["discrimination"] + d["difficulty"] + d["rest"])
    assert d["miscalibration"] < 0.01


def test_bucket_edges():
    table = scoring.buckets([(p, 1) for p in (0.2, 0.39, 0.4, 0.6, 0.99)])
    assert [(round(lo, 1), n) for lo, _, n, _, _ in table] == [
        (0.2, 2), (0.4, 1), (0.6, 1), (0.8, 1)]


def test_aggregation_by_hand():
    assert aggregate.geometric_odds([0.2, 0.8]) == pytest.approx(0.5)
    assert aggregate.trimmed_mean([0.01, 0.4, 0.5, 0.6, 0.99]) == pytest.approx(0.5)
    assert aggregate.extremize(0.7, 1) == pytest.approx(0.7)
    assert aggregate.extremize(0.7, 2) > 0.7 > aggregate.extremize(0.7, 0.5)


def test_hedge_keeps_its_guarantee():
    rng = random.Random(3)
    for skill in (0.0, 1.0):
        losses, total = {"a": 0.0, "b": 0.0, "c": 0.0}, 0.0
        for p, y in world(rng, 400):
            ps = {"a": p, "b": rng.uniform(0.01, 0.99), "c": aggregate.extremize(p, skill)}
            w = aggregate.hedge_weights(losses)
            total += scoring.brier(sum(w[k] * ps[k] for k in ps), y)
            losses = {k: losses[k] + scoring.brier(ps[k], y) for k in ps}
        assert total <= min(losses.values()) + 2 * math.log(3)


@pytest.mark.parametrize("truth", [0.5, 1.0, 2.0])
def test_platt_recovers_timid_and_bold_forecasters(truth):
    pairs = [(aggregate.extremize(p, 1 / truth), y) for p, y in world(random.Random(5), 4000)]
    slope, shift = calibrate.fit_platt(pairs)
    assert slope == pytest.approx(truth, rel=0.12) and abs(shift) < 0.15


def test_platt_changes_little_on_little_data():
    slope, shift = calibrate.fit_platt([(0.7, 1), (0.6, 0), (0.8, 1)])
    assert abs(slope - 1) < 0.25 and abs(shift) < 0.25


def test_verdicts_survive_daily_peeking():
    """Two equally good forecasters: a winner must almost never be declared, at any time."""
    rng, false = random.Random(7), 0
    for _ in range(300):
        n = total = squares = 0
        for _ in range(400):
            gap = rng.gauss(0, 0.15)
            n, total, squares = n + 1, total + gap, squares + gap * gap
            if n >= 20:
                m = total / n
                sd = math.sqrt((squares - n * m * m) / (n - 1))
                if abs(m) > compare.margin(n, sd):
                    false += 1
                    break
    assert false / 300 <= 0.07


def test_related_questions_count_once():
    rows = [{"p": {"a": 0.9, "b": 0.5}, "y": 1, "cluster": "x"}] * 50
    rows += [{"p": {"a": 0.5, "b": 0.5}, "y": 1, "cluster": "y"}, {"p": {"a": 0.9}, "y": 1,
                                                                  "cluster": "z"}]
    c = compare.compare(rows, "a", "b")
    assert (c["shared"], c["clusters"], c["verdict"]) == (51, 2, "too early")
    assert c["gap"] == pytest.approx(0.12)


def test_clear_winner_is_found():
    rng = random.Random(9)
    rows = [{"p": {"good": p, "bad": 1 - p}, "y": y, "cluster": i}
            for i, (p, y) in enumerate(world(rng, 60))]
    assert compare.compare(rows, "good", "bad")["verdict"] == "good"
    assert compare.clusters_needed(0.1, 0.15) < compare.clusters_needed(0.03, 0.15)


def test_base_rates():
    p, lo, hi = baserate.rate(0, 10)
    assert p == pytest.approx(0.5 / 11) and lo < p < hi
    assert baserate.rescale(0.19, 1, 2) == pytest.approx(0.1)
    with pytest.raises(ValueError):
        baserate.rate(3, 2)


def test_causal_evidence_points_the_right_way():
    def pooled(real, seed):
        rng = random.Random(seed)
        return causal.evidence([(0.6, 0.2, held, rng.random() < (real if held else 0.2))
                                for held in (rng.random() < 0.5 for _ in range(150))])
    assert causal.verdict(pooled(0.6, 1)) == "supported"
    assert causal.verdict(pooled(0.2, 1)) == "retire"
    assert causal.evidence([(0.6, 0.2, True, True)] * 2) == pytest.approx(2 * math.log(1.5))


def test_scenarios_follow_signposts():
    priors = {"boom": 0.3, "bust": 0.3, "other": 0.4}
    post = {"boom": 0.9, "bust": 0.1, "other": 0.5}
    now = scenario.update(priors, [(post, True)] * 6)
    assert max(now, key=now.get) == "boom" and sum(now.values()) == pytest.approx(1)
    assert scenario.update(priors, []) == pytest.approx(priors)
    assert 0.1 < scenario.implied(now, post) < 0.9


def test_break_alarm_is_rare_until_the_world_changes():
    rng = random.Random(11)
    calm = sum(len(breaks.watch(world(rng, 200))[0]) for _ in range(100))
    assert calm <= 100  # one per 200 questions on average, at most
    delays = []
    for _ in range(40):
        shifted = [(p, int(rng.random() < aggregate.sigmoid(aggregate.logit(p) + 1)))
                   for p in (rng.uniform(0.1, 0.9) for _ in range(400))]
        alarms, _ = breaks.watch(shifted)
        assert alarms
        delays.append(alarms[0][0])
    assert mean(delays) < 100


def prices(rng, days, shock=0.0, at=None):
    asset, bench, a, b = [], [], 100.0, 100.0
    for i in range(days):
        m = rng.gauss(0.0004, 0.01)
        b *= math.exp(m)
        a *= math.exp(1.3 * m + rng.gauss(0, 0.012) + (shock if i == at else 0))
        day = f"{2026 + i // 336}-{i // 28 % 12 + 1:02d}-{i % 28 + 1:02d}"
        asset.append((day, a)), bench.append((day, b))
    return asset, bench


def test_event_study_finds_a_shock_and_not_much_else():
    rng = random.Random(13)
    asset, bench = prices(rng, 330, shock=0.15, at=300)
    r = event_study.event_study(asset, bench, asset[300][0])
    assert r["rarity"] < 0.02 and 0.08 < r["move"] < 0.25 and r["beta"] == pytest.approx(1.3, abs=0.3)
    false = 0
    for _ in range(300):
        asset, bench = prices(rng, 330)
        false += event_study.event_study(asset, bench, asset[300][0])["rarity"] <= 0.05
    assert false / 300 < 0.10


def test_event_study_needs_a_finished_window_and_history():
    asset, bench = prices(random.Random(1), 330)
    with pytest.raises(ValueError, match="finished"):
        event_study.event_study(asset, bench, asset[-2][0])
    with pytest.raises(ValueError, match="100"):
        event_study.event_study(asset, bench, asset[50][0])


def test_relative_return_starts_after_registration():
    asset = [("2027-01-04", 50), ("2027-01-05", 100), ("2027-01-06", 110), ("2027-01-07", 999)]
    bench = [(d, 100) for d, _ in asset]
    assert event_study.relative_return(asset, bench, "2027-01-04", "2027-01-06") == pytest.approx(
        math.log(1.1))
