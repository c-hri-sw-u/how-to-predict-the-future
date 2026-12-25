"""Applies the algorithms to the ledger. The terminal report and the site both read this."""

from statistics import mean, median, stdev

from .algorithms import aggregate, breaks, calibrate, causal, compare, scenario, scoring
from .ledger import as_date, as_time, read_yaml


def horizon(q, settings):
    days = (as_date(q["deadline"]) - as_date(q["at"])).days
    return ("short" if days <= settings["short_days"]
            else "medium" if days <= settings["medium_days"] else "long")


def settled(book):
    """One row per question settled yes or no, oldest settlement first.

    The first forecast of each forecaster is the one that counts. Later ones show updating.
    """
    firsts = {}
    series = {}
    for f in book.all_forecasts():
        firsts.setdefault((f["question"], f["by"]), f)
        series.setdefault((f["question"], f["by"]), []).append((as_time(f["at"]), f["p"]))
    rows = []
    for r in book.all_resolutions():
        if r["outcome"] == "void":
            continue
        q = book.question(r["question"])
        mine = {by: firsts[q["id"], by] for by in book.config["forecasters"]
                if (q["id"], by) in firsts}
        rows.append({
            "q": q, "y": int(r["outcome"] == "yes"), "settled": r["at"], "value": r.get("value"),
            "p": {by: f["p"] for by, f in mine.items()},
            "at": {by: f["at"] for by, f in mine.items()},
            "series": {by: series[q["id"], by] for by in mine},
            "horizon": horizon(q, book.config["settings"]),
            "cluster": q.get("event") or q["id"],
        })
    for row in rows:
        row["p"].update(derive(book.config, row["p"], row["at"], rows))
    return rows


def derive(config, p, at, rows):
    """Combined forecasts for one question, using only results known when it was made."""
    out = {}
    for name, d in config["derived"].items():
        members = [m for m in d["from"] if m in p]
        if not members or (len(members) < len(d["from"]) and not d.get("any")):
            continue
        ps = [p[m] for m in members]
        if d["method"] in aggregate.SIMPLE:
            out[name] = aggregate.SIMPLE[d["method"]](ps)
            continue
        made = max(at[m] for m in members)
        past = [r for r in rows if r["settled"] < made and all(m in r["p"] for m in members)]
        if d["method"] == "platt":
            if len(past) >= config["settings"]["platt_min"]:
                fit = calibrate.fit_platt([(r["p"][members[0]], r["y"]) for r in past])
                out[name] = calibrate.apply_platt(ps[0], fit)
        elif d["method"] == "hedge":
            losses = {m: sum(scoring.brier(r["p"][m], r["y"]) for r in past) for m in members}
            weights = aggregate.hedge_weights(losses)
            out[name] = sum(weights[m] * p[m] for m in members)
        else:
            raise ValueError(f"unknown method {d['method']} for {name}")
    return out


def names(config):
    return {k: v.get("label", k) for k, v in {**config["forecasters"], **config["derived"]}.items()}


def scoreboard(config, rows):
    out = []
    for by, label in names(config).items():
        pairs = [(r["p"][by], r["y"]) for r in rows if by in r["p"]]
        if not pairs:
            continue
        updating = [t for r in rows if by in r["series"] and (t := scoring.time_weighted_brier(
            r["series"][by], r["y"], as_time(r["settled"]))) is not None]
        out.append({
            "by": by, "label": label, "n": len(pairs), **scoring.decompose(pairs),
            "log_score": mean(scoring.log_score(p, y) for p, y in pairs),
            "ranking": scoring.ranking(pairs),
            "over_time": mean(updating) if updating else None,
            "calibration": scoring.buckets(pairs),
        })
    return out


def selection(book, rows):
    """Did the developments I picked matter more than the ones I passed over?"""
    cands = {}
    for path in sorted(book.root.glob("months/2*/candidates.yaml")):
        cands.update({c["id"]: c for c in read_yaml(path)})
    checks = [(cands[r["q"]["event"]], r["y"], r["horizon"]) for r in rows
              if r["q"]["kind"] == "importance" and r["q"].get("event") in cands]
    out = {}
    for key, label in (("short", "3 months"), ("medium", "12 months")):
        for flag, word in ((True, "picked"), (False, "passed over")):
            ys = [y for c, y, h in checks if h == key and bool(c.get("selected")) is flag]
            if ys:
                out[f"{label}, {word}"] = {"rate": mean(ys), "n": len(ys)}
    leads = {c["id"]: (as_date(c["mainstream"]) - as_date(c["noticed"])).days
             for c, y, _ in checks
             if y and c.get("selected") and c.get("mainstream") and c.get("noticed")}
    return {"rates": out, "lead_days": median(leads.values()) if leads else None,
            "lead_n": len(leads)}


def market_tests(rows):
    """Paper positions: each view held long or short against its benchmark, equal size."""
    gains = [r["value"] * (1 if r["q"]["test"]["direction"] == "up" else -1)
             for r in rows if r["q"].get("test") and r["value"] is not None]
    if not gains:
        return None
    out = {"n": len(gains), "hit_rate": mean(g > 0 for g in gains), "mean_gain": mean(gains),
           "margin": None}
    if len(gains) > 1:
        out["margin"] = compare.margin(len(gains), stdev(gains))
    return out


def reactions(book):
    """Did markets move on the developments I rated important, after I had listed them?"""
    cands = {}
    for path in sorted(book.root.glob("months/2*/candidates.yaml")):
        cands.update({c["id"]: c for c in read_yaml(path)})
    rows = [{**r, "title": cands[r["event"]]["title"], "p": cands[r["event"]].get("p_3m"),
             "ahead": bool(cands[r["event"]].get("noticed"))
             and as_date(cands[r["event"]]["noticed"]) < as_date(r["day"])}
            for r in book.reactions if r["event"] in cands]
    ahead = [(r["p"], int(r["rarity"] <= 0.05)) for r in rows if r["ahead"] and r["p"]]
    return {"rows": rows, "ahead": len(ahead), "unusual": sum(y for _, y in ahead),
            "ranking": scoring.ranking(ahead)}


def mechanisms(book):
    groups = {}
    for e in book.edges:
        g = groups.setdefault(e["mechanism"], {"edges": 0, "claims": []})
        g["edges"] += 1
        for key, held in (("question_if", True), ("question_if_not", False)):
            r = book.resolution(e[key])
            if r and r["outcome"] != "void":
                g["claims"].append((e["p_if"], e["p_if_not"], held, r["outcome"] == "yes"))
    out = []
    for name, g in sorted(groups.items()):
        log_odds = causal.evidence(g["claims"])
        out.append({"mechanism": name, "edges": g["edges"], "tests": len(g["claims"]),
                    "log_odds": log_odds,
                    "verdict": causal.verdict(log_odds, book.config["settings"]["mechanism_odds"])})
    return out


def scenarios(book):
    out = []
    for s in book.scenarios:
        done, still = [], []
        for post in s["signposts"]:
            r = book.resolution(post["question"])
            if r is None:
                still.append(post)
            elif r["outcome"] != "void":
                done.append((post["p"], r["outcome"] == "yes"))
        priors = {k: v["prior"] for k, v in s["scenarios"].items()}
        now = scenario.update(priors, done, book.config["settings"]["scenario_temper"])
        out.append({"id": s["id"], "title": s["title"], "prior": priors, "now": now,
                    "signposts_settled": len(done),
                    "implied": {p["question"]: scenario.implied(now, p["p"]) for p in still}})
    return out


def analyse(book):
    config, rows = book.config, settled(book)
    settings = config["settings"]
    world = [r for r in rows if r["q"]["kind"] not in ("importance", "premise", "market")]
    market = [r for r in rows if r["q"]["kind"] == "market"]
    importance = [r for r in rows if r["q"]["kind"] == "importance"]
    slices = {}
    for title, key in (("horizon", lambda r: r["horizon"]), ("kind", lambda r: r["q"]["kind"]),
                       ("domain", lambda r: r["q"].get("domain", "general"))):
        groups = {}
        for r in world:
            if "me" in r["p"]:
                groups.setdefault(key(r), []).append(scoring.brier(r["p"]["me"], r["y"]))
        slices[title] = {k: {"brier": mean(v), "n": len(v)} for k, v in sorted(groups.items())}
    base = [(r["p"]["base_rate"], r["y"], r["q"]["id"]) for r in world if "base_rate" in r["p"]]
    alarms, level = breaks.watch([(p, y) for p, y, _ in base], settings["break_run_length"])
    return {
        "questions": len(book.questions), "settled": len(world),
        "world": scoreboard(config, world), "importance": scoreboard(config, importance),
        "market": scoreboard(config, market), "market_tests": market_tests(market),
        "reactions": reactions(book),
        "comparisons": [compare.compare(world, a, b, settings["alpha"], settings["min_clusters"])
                        for a, b in config["comparisons"]],
        "my_brier_by": slices, "selection": selection(book, rows),
        "mechanisms": mechanisms(book), "scenarios": scenarios(book),
        "breaks": {"alarms": [{"question": base[i][2], "base_rates": how} for i, how in alarms],
                   "level": level},
    }


def as_text(a, config):
    label = names(config)
    out = [f"{a['questions']} questions, {a['settled']} world questions settled.",
           "Brier: 0 is perfect, 0.25 is always saying 50%. Ranking: 1 is perfect, 0.5 is guessing."]
    for title, board in (("World questions", a["world"]), ("Importance", a["importance"]),
                         ("Market tests", a["market"])):
        if board:
            out.append(f"\n{title}")
        for s in board:
            rank = "   -" if s["ranking"] is None else f"{s['ranking']:.2f}"
            out.append(f"  {s['label']:<24} n={s['n']:<4} Brier {s['brier']:.3f}  ranking {rank}"
                       f"  miscalibration {s['miscalibration']:.3f}  log {s['log_score']:.2f}")
    shown = [c for c in a["comparisons"] if c["gap"] is not None]
    if shown:
        out.append("\nHead to head (positive: the first is better)")
    for c in shown:
        verdict = label.get(c["verdict"], c["verdict"]) + (
            " ahead" if c["verdict"] in label else "")
        out.append(f"  {label[c['a']]} vs {label[c['b']]}: {c['gap']:+.3f} ± {c['margin']:.3f}, "
                   f"{c['shared']} questions in {c['clusters']} clusters: {verdict}")
    me = next((s for s in a["world"] if s["by"] == "me"), None)
    if me:
        out.append("\nMy calibration")
        out += [f"  {lo:.0%}-{hi:.0%}: n={n}, said {p:.0%}, happened {y:.0%}"
                for lo, hi, n, p, y in me["calibration"]]
        for title, groups in a["my_brier_by"].items():
            out.append(f"  by {title}: " + ", ".join(
                f"{k} {v['brier']:.3f} (n={v['n']})" for k, v in groups.items()))
    if a["selection"]["rates"]:
        out.append("\nSelection: share that still mattered at the check")
        out += [f"  {k}: {v['rate']:.0%} (n={v['n']})" for k, v in a["selection"]["rates"].items()]
        if a["selection"]["lead_days"] is not None:
            out.append(f"  median lead over the mainstream on hits: "
                       f"{a['selection']['lead_days']:+g} days (n={a['selection']['lead_n']})")
    if a["market_tests"]:
        m = a["market_tests"]
        spread = f" ± {m['margin']:.1%}" if m["margin"] is not None else ""
        out.append(f"\nPaper positions: {m['n']}, right {m['hit_rate']:.0%}, "
                   f"mean gain over benchmark {m['mean_gain']:+.1%}{spread}")
    if a["reactions"]["rows"]:
        r = a["reactions"]
        out.append(f"\nMarket reactions: {r['unusual']} of {r['ahead']} developments listed in "
                   "advance moved their asset unusually (top 5% of ordinary stretches)")
        out += [f"  {x['title']}: {x['asset']} {x['move']:+.1%}, rarity {x['rarity']:.0%}"
                for x in r["rows"]]
    if a["mechanisms"]:
        out.append("\nCausal mechanisms")
        out += [f"  {m['mechanism']}: {m['edges']} edges, {m['tests']} tests, "
                f"log-odds {m['log_odds']:+.2f}, {m['verdict']}" for m in a["mechanisms"]]
    for s in a["scenarios"]:
        out.append(f"\nScenarios: {s['title']} ({s['signposts_settled']} signposts settled)")
        out += [f"  {k}: {s['prior'][k]:.0%} -> {v:.0%}" for k, v in s["now"].items()]
    for alarm in a["breaks"]["alarms"]:
        out.append(f"\nBase rates look {alarm['base_rates']} as of {alarm['question']}. "
                   "Check whether the reference classes still apply.")
    return "\n".join(out)
