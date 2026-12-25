---
name: resolve
description: Settle questions that are due and review the month. Use weekly, and for the monthly review.
---
# Resolve

1. Run `python -m htpf due --days 0`.
2. For each question start one `judge` agent with the output of `python -m htpf brief <id>`,
   minus the estimating instructions. Never tell it a forecast.
3. Show the user the verdict and its source. For an importance test, ask for the user's own
   verdict before showing the judge's; if either says no, it is `no`.
4. Record with `python -m htpf resolve <id> <outcome> --source <link>`. TOO EARLY is not
   recorded.
5. At month end run `python -m htpf score` and help fill in `months/<month>/review.md`.
   Quote sample sizes. Do not explain a single miss as a lesson; look for the same error
   three times.
6. The daily run lists questions a platform has settled. Treat that as a hint and check our own
   criteria; the two can differ. Market tests settle themselves.
