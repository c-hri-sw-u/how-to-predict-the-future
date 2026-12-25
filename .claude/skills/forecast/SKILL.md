---
name: forecast
description: Turn a development into scored questions and forecast them with an independent AI panel.
---
# Forecast

1. Draft two questions per picked development, following `tools/question-checklist.md`. At
   least one must resolve within 90 days. The user approves the wording. Register with
   `python -m htpf ask`.
2. **The user goes first.** Ask for a base rate with its reference class, then their own
   number and one sentence why. Record both. Say nothing about your own view until then.
   The tool refuses an AI number that comes earlier.
3. Run `python -m htpf brief <id>` and start five `forecaster` agents in parallel with
   exactly that text and nothing else.
4. Record all five with one command: `python -m htpf forecast <id> p1 p2 p3 p4 p5 --by ai`.
   The tool takes the simple mean. Do not replace it with your own synthesis.
5. If the user and the panel differ by more than 15 points, or the panel's spread exceeds
   30, start one `red-team` agent on the reasoning of both sides.
6. Look up a market or crowd number for the same question, if there is one. Tie it
   with `python -m htpf link <id> <source> <ref>` so the daily run records it, or enter it with
   `--by market` or `--by crowd` and the link in `--note`. Add `--invert` if their YES is our NO,
   and do not link a question whose criteria differ in a way that matters.
7. Show everything side by side. The user sets the `team` number, the one that is published.
   Default: the mean of the user's and the panel's.
8. For a causal claim, register the two conditional questions, then the pair with
   `python -m htpf edge` under a mechanism already in use where one fits. Ask for the best rival
   explanation.
9. If the view should show up in a price, offer a `python -m htpf market-test`. The user names the
   asset, the direction and the probability before anyone looks at the chart.
10. Run `python -m htpf check`.
