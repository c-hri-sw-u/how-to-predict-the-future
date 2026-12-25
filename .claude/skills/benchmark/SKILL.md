---
name: benchmark
description: Put a think tank's published outlook on the same scoreboard. Use when an annual or quarterly outlook appears.
---
# Benchmark

Arguments: the publication's link.

The user must not see the think tank's ratings before forecasting. Do not show, quote or
hint at them until step 4.

1. Open the publication. List its claims about the period ahead without any likelihood,
   rank or tone.
2. Turn each into a question a stranger could settle. The wording must be fair to the
   authors: if they were right in their own terms, it should resolve YES. Drop claims that
   cannot be settled, and record how many were dropped in the month's review.
3. Run the forecast skill on them, up to and including the AI panel. The panel is told not
   to consult the publication.
4. Now convert the think tank's words with the table in METHOD.md and record them
   with `--by <name> --note "<who>, <title>, '<their word>', <link>"`.
   `<name>` is the institution in `config.yaml`; for a new one, add a line under `forecasters`
   with `blind` and `note`, and add it to `thinktank` under `derived`.
5. The user sets the `team` number. It is compared with the think tank's, so disclose the gap:
   note the publication date, since forecasting later is an advantage.
