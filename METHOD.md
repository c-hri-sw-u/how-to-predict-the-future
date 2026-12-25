# Method

The aim is analysis that stands next to that of leading think tanks, on one beat, with a
public record of how often it was right. Most outlooks are published without probabilities or scores. That is the opening.

**Beat:** AI and what it changes: capability, compute, companies, regulation, labour, geopolitics.
Up to a third of the questions may come from elsewhere, to keep the view wide.

## Who does what

| Role | Does | Cannot see |
| --- | --- | --- |
| Me | Pick, forecast first, decide the published number, write the judgment | The AI, market, crowd or think tank number, until mine is recorded |
| Scouts (4) | Search through four lenses, one of them deliberately mainstream | My list |
| Forecasters (5) | Independent probabilities, averaged by the tool | Any other number |
| Red team | Attacks reasoning and drafts | |
| Judge | Settles questions from the criteria | What anyone forecast |

The blindness is partly mechanical: forecasters and judges have web tools but no file access,
and the tool refuses other numbers before mine. It still depends on not pasting them a number.

Why five runs and a plain mean: in the AIA Forecaster study, accuracy improved sharply from
one run to five and little after that, and letting a language model merge the forecasts did
worse than a simple average ([paper](https://arxiv.org/abs/2511.07678)).

## The month

| When | Step | Command |
| --- | --- | --- |
| Week 1 | Longlist of 12 to 15, pick five, score the importance of all | `/scan 2027-01` |
| Week 2 | Two questions per pick, at least one settling within 90 days | `/forecast` |
| Week 3 | Write the brief | `/publish` |
| Week 4 | Settle, score, review, change one thing | `/resolve` |
| Any time | Restate a view as an asset beating its benchmark | `python -m htpf market-test` |
| Daily, by itself | Pull market numbers, settle market tests, rebuild the scoreboard | `.github/workflows/daily.yml` |
| Whenever an outlook appears | Answer the same questions as the think tank | `/benchmark <link>` |

## Importance

A development is **important at a check date** if at least one of the five biggest developments
of the preceding month would have differed materially in timing, size or direction without it.
A fresh AI judge and I answer separately; if either says no, it is no. Checks run after 3 and
12 months.

Every candidate is scored, including those passed over. Without them there would be no way to
tell good selection from a generous test.

Lead time is `mainstream` minus `noticed`, where mainstream means the first day on Wikipedia's
Current events portal. It is only reported next to the hit rate, because listing everything
early is easy.

## Financial markets as a judge

Prices are fast, public and hard to argue with, so they are used in two ways.

- **Did it matter?** A candidate can name an asset that should react. After the news breaks, an
  event study measures the move beyond what the benchmark explains, and how often an ordinary
  stretch of days moved as much. Only candidates listed *before* the news count as foresight.
- **Was the view worth anything?** `market-test` restates a view as "this asset beats this
  benchmark by this date". It settles itself from prices. These are paper positions, not advice,
  and are scored apart from the main record.

Two limits. A price moves on *surprise*, so an important development that everyone expected
moves nothing. And an asset can beat its benchmark for reasons unrelated to the view, so a
single win proves little. Name the asset before looking at its price.

## Causal claims

A claim that A leads to B is written as two conditional questions: B if A, and B if not A.
Only one of them will ever settle, so one edge says little. Telling 50% from 20% at odds of
ten to one takes about eight settled cases, and sometimes twenty. Evidence is
therefore pooled by **mechanism**, for example "export controls speed up domestic
substitution", and a mechanism is retired at ten to one against.

A conditional forecast that comes true shows that A predicts B, not that A causes it. A shared
cause does the same. Each mechanism needs a written rival explanation before it is called supported.

## Scoring

How each calculation works, and where it breaks, is in [docs/algorithms.md](docs/algorithms.md)
([中文](docs/algorithms.zh.md)).

- The first forecast counts. Later ones are kept to show updating.
- Brier score, always against others on the same questions, with a 95% margin.
- Questions about one development count as one. Below 20 developments it is "too early"; a gap
  inside the margin is "too close to call". The margin stays valid under daily looking.
- Importance questions are reported apart, so they cannot pad the main record.
- Only live forecasts count. Past events are for practising base rates, because neither a model
  nor I can unknow what happened.

### Think tanks

Outlooks use words. They are converted with this table, fixed on 25 December 2026:

| Their word | Counted as | Name in `config.yaml` |
| --- | --- | --- |
| High, likely, probable | 0.75 | `high` |
| Moderate, even chance | 0.50 | `moderate` |
| Low, unlikely | 0.20 | `low` |
| Stated as fact, or listed as a top risk without a rating | 0.75 | `listed` |

A different table would give a different Brier score, so the **ranking** score matters more: the
chance that something that happened was rated above something that did not. It uses only the
order. Forecasting after publication is an advantage, and is disclosed with every comparison.

## Publication standard

1. Every statement about the future has a question id and a probability.
2. Every fact links to its source.
3. The strongest opposing case is included.
4. Interests that could bias the work are stated.
5. The full record is shown, including who did better.
