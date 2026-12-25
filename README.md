# How to Predict the Future (HTPF)

One person and a team of AI analysts, forecasting what AI changes in the world, with every
prediction registered in advance and scored in public against markets, crowds and think tanks.

- [PREMISES.md](PREMISES.md): what this rests on, and how each premise could fail
- [METHOD.md](METHOD.md): how a month works, and how things are scored
- [docs/algorithms.md](docs/algorithms.md): every calculation explained ([中文](docs/algorithms.zh.md))
- [publications/](publications): briefs and reports
- [reading/reading-list.md](reading/reading-list.md): the reading list (in Chinese)

## Use

```sh
pip install -r requirements.txt
python -m htpf score            # the scoreboard
python -m htpf due              # what settles soon
python -m htpf base-rate 3/40 5/22   # an outside view from reference classes
python -m htpf needed 0.05           # developments needed to show a gap that size
python -m htpf --help
```

In Claude Code the monthly steps are `/scan`, `/forecast`, `/publish` and `/resolve`, plus
`/benchmark` for think tank outlooks.

## Change it

`config.yaml` holds every choice. No code is needed to add an opponent, a combined forecast or a
comparison. A new platform is one function in `htpf/sources/`, a new price provider one in
`htpf/prices.py`, and a new way to combine forecasts one in `htpf/algorithms/aggregate.py`.

| Part | Job |
| --- | --- |
| `ledger/`, `graph/` | The record. `*.auto.yaml` is written by the daily run, the rest by hand |
| `htpf/ledger.py` | Adds and validates entries |
| `htpf/algorithms/` | The calculations, each independent of the ledger |
| `htpf/analysis.py` | Applies them to the ledger |
| `htpf/sources/`, `htpf/prices.py` | Outside numbers |
| `htpf/site.py` | The public page |

## Publish it

1. Settings > Pages > Source: GitHub Actions. The scoreboard is then rebuilt daily.
2. Optional repository secrets: `TIINGO_TOKEN` for prices, `METACULUS_TOKEN` for community
   predictions. Without them those numbers are skipped and everything else still runs.

The ledger only grows. A check on every pull request rejects changes to earlier entries.

For forecasts that should not be public, keep a second ledger in another folder:

```sh
export HTPF_ROOT=/path/to/private-ledger
python -m htpf init
```

## Status

Set up in December 2026. The first live month is January 2027. Nothing has been scored yet.
