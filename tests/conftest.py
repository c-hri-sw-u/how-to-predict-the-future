import copy
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from htpf.cli import load_config  # noqa: E402
from htpf.ledger import Book, init  # noqa: E402

T0, T1 = "2027-01-05T09:00:00Z", "2027-02-05T09:00:00Z"


@pytest.fixture
def book(tmp_path, monkeypatch):
    monkeypatch.setattr("htpf.ledger.now", lambda: "2027-01-20T09:00:00Z")
    init(tmp_path)
    config = copy.deepcopy(load_config(REPO))
    config["prices"] = {"provider": "csv", "path": "prices", "benchmark": "SPY"}
    return Book(tmp_path, config)


@pytest.fixture
def ask(book):
    def make(**kw):
        return book.ask("Will it rain?", "Station log", "2027-02-01", at=T0, **kw)["id"]
    return make
