import subprocess

import pytest
from conftest import REPO, T0, T1

from htpf import cli
from htpf.ledger import FILES, Book, LedgerError, new_month

TEMPLATE = REPO / "months" / "_template"


def test_entries_survive_a_reload(book, ask):
    q = ask(domain="天气")
    book.forecast(q, "me", 0.7, at=T0)
    again = Book(book.root, book.config)
    assert again.questions == book.questions and again.forecasts == book.forecasts
    assert again.problems() == []


def test_blind_forecasters_wait_for_mine(book, ask):
    q = ask()
    book.forecast(q, "base_rate", 0.4, at=T0)
    blind = [k for k, v in book.config["forecasters"].items() if v.get("blind")]
    assert {"ai", "market", "cfr"} <= set(blind)
    for by in blind:
        with pytest.raises(LedgerError, match="your own forecast"):
            book.forecast(q, by, 0.5, note="x", at=T0)
    book.append("forecasts", {"question": q, "at": T0, "by": "ai", "p": 0.5})
    assert any("before mine" in p for p in book.problems())


def test_think_tank_must_be_quoted(book, ask):
    q = ask()
    book.forecast(q, "me", 0.5, at=T0)
    with pytest.raises(LedgerError, match="note"):
        book.forecast(q, "cfr", 0.75, at=T0)


def test_runs_are_averaged_and_kept(book, ask):
    q = ask()
    book.forecast(q, "me", 0.5, at=T0)
    f = book.forecast(q, "ai", [0.2, 0.3, 0.7], at=T0)
    assert f["p"] == pytest.approx(0.4) and f["runs"] == [0.2, 0.3, 0.7]


def test_nothing_after_settlement(book, ask):
    q = ask()
    book.resolve(q, "yes", "log", at=T1)
    with pytest.raises(LedgerError):
        book.forecast(q, "me", 0.9)
    with pytest.raises(LedgerError):
        book.resolve(q, "no", "log")


@pytest.mark.parametrize("p", [0, 1, 1.2, True, float("nan")])
def test_certainty_is_refused(book, ask, p):
    with pytest.raises(LedgerError):
        book.forecast(ask(), "me", p)


def test_register_month_runs_once_and_checks_first(book):
    folder = new_month(book.root, "2027-01", TEMPLATE)
    with pytest.raises(LedgerError):
        book.register_month("2027-01", at=T0)
    assert book.questions == []
    (folder / "candidates.yaml").write_text(
        "- {id: 2027-01-01, title: A, p_3m: 0.7, p_12m: 0.4}\n", encoding="utf-8")
    assert book.register_month("2027-01", at=T0) == 2
    assert book.register_month("2027-01", at=T0) == 0


def test_edges_and_scenarios_are_validated(book, ask):
    with pytest.raises(LedgerError, match="no condition"):
        book.edge("A", "B", "m", 0.6, 0.2, ask(), ask(), "chance")
    q = ask()
    good = {"title": "T", "scenarios": {"boom": {"prior": 0.6}, "other": {"prior": 0.4}},
            "signposts": [{"question": q, "p": {"boom": 0.8, "other": 0.3}}]}
    book.scenario_set(good, at=T0)
    for bad in ({**good, "scenarios": {"boom": {"prior": 0.6}, "other": {"prior": 0.3}}},
                {**good, "scenarios": {"a": {"prior": 0.6}, "b": {"prior": 0.4}}},
                {**good, "signposts": [{"question": q, "p": {"boom": 0.8}}]}):
        with pytest.raises(LedgerError):
            book.scenario_set(bad)


def test_append_only_check(book, ask):
    def git(*args):
        subprocess.run(["git", "-C", str(book.root), "-c", "user.name=t", "-c", "user.email=t@t",
                        "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)
    q = ask()
    git("init"), git("add", "."), git("commit", "-m", "x")
    book.forecast(q, "me", 0.3, at=T0)
    assert book.rewritten("HEAD") == []
    path = book.root / FILES["questions"]
    path.write_text(path.read_text().replace("rain", "snow"))
    assert len(book.rewritten("HEAD")) == 1
    with pytest.raises(LedgerError):
        book.rewritten("nonsense")


def test_brief_hides_my_forecast(book, ask, capsys):
    q = ask()
    book.forecast(q, "me", 0.37, note="secret", at=T0)
    assert cli.main(["--root", str(book.root), "brief", q]) == 0
    out = capsys.readouterr().out
    assert "Will it rain?" in out and "0.37" not in out and "secret" not in out


def test_the_repository_ledger_is_valid():
    assert cli.main(["check"]) == 0
