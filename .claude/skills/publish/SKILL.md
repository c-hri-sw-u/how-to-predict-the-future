---
name: publish
description: Write the monthly brief or a quarterly report from the ledger, to the project's publication standard.
---
# Publish

1. Copy `publications/_template.md` to `publications/<YYYY-MM>-<slug>.md`.
2. The user writes the judgment: what matters, why, and what they expect. Help with structure,
   sources and numbers. Do not write their opinion for them.
3. Every statement about the future carries a question id and its `team` probability. Every
   fact links to a page you opened.
4. Start one `red-team` agent on the draft. Fix what it gets right. What stays in dispute goes
   under "The case against".
5. Paste the current scoreboard from `python -m htpf score`, including where others did better.
6. Commit on a branch. The user decides when it is merged and shared.
