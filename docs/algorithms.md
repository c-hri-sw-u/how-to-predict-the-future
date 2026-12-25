# Algorithms

What each calculation does, why it was chosen, and where it breaks. The code is in
`htpf/algorithms/`, and `tests/test_algorithms.py` checks each one, by hand or against a
simulated world where the true answer is known. [中文版](algorithms.zh.md)

Notation: `p` is a forecast probability, `y` is 1 if it happened and 0 if not.

## 1. Scoring (`scoring.py`)

**Brier score.** `(p - y)²`. Zero is perfect; always saying 50% scores 0.25. It is *proper*:
stating what you truly believe gives the best expected score, so there is nothing to game.

**Log score.** `-log₂(probability given to what happened)`, in bits. It punishes a confident
miss much harder: 99% on something that fails costs 6.6 bits, 80% costs 2.3. Read it when
extreme forecasts matter.

**Ranking.** The chance that something that happened was rated above something that did not.
0.5 is guessing. It uses only the order, so it stays fair when an institution says "high" and
we had to choose a number for it. It says nothing about calibration.

**Three parts of the Brier score** (Murphy's decomposition):

    Brier = miscalibration - discrimination + difficulty + rest

*Miscalibration* is the gap between what was said and how often it happened. *Discrimination* is
how well the forecasts separate cases. *Difficulty* belongs to the questions, not the forecaster.
`rest` is the detail lost by grouping forecasts into five buckets.

**Score over time.** The Brier score averaged over the days each forecast stood. Rewards
changing your mind early. The first forecast remains the official one.

## 2. Combining (`aggregate.py`)

**Mean.** The default for the AI panel. In the [AIA Forecaster study](https://arxiv.org/abs/2511.07678)
a plain mean did better than asking a language model to merge the forecasts.

**Median, trimmed mean.** Ignore outliers. Useful once there are many forecasts.

**Geometric mean of odds.** Averages in log-odds. Gives more say to forecasts near 0 or 1, which
helps if they are confident for a reason and hurts if they are not.

**Extremizing.** Pushes a combined forecast away from 50%, because people who each hold part of
the evidence are jointly surer than their average. Do not choose the strength by feel; section 3
learns it.

**Weighted pool (Hedge).** Weights proportional to `exp(-½ × total Brier loss so far)`.
With results known one at a time, its total loss is never more than `2 ln N` above that of the best of
N forecasters, without knowing in advance who that is. Results that arrive late weaken the guarantee.

## 3. Recalibration (`calibrate.py`)

Fits `p' = sigmoid(slope × logit(p) + shift)` to earlier results (Platt scaling). A slope above 1
means the source was too timid, which the same study reports for language models. A penalty pulls towards "change
nothing", so a handful of results changes little. It starts after 50 settled questions, and each
forecast is adjusted only with results known when it was made.

*Breaks when* the source changes, for example with a new AI model. Then the past no longer describes it.

## 4. Who is better (`compare.py`)

For every shared question, take the difference in Brier score. Questions about the same
development are averaged into one, because they succeed and fail together.

An ordinary 95% margin is valid for one look. A public scoreboard is looked at daily, and
with enough looks chance alone will produce a "winner". This uses a **confidence sequence**, whose margin
holds at all times at once ([Waudby-Smith et al.](https://arxiv.org/abs/2103.06476)):

    margin = sd × √( 2(nρ² + 1) / (n²ρ²) × ln( √(nρ² + 1) / 0.05 ) )

In the test, two equally good forecasters are compared on up to 400 developments and checked after each one.
The rate of false winners must stay below 7%. It is an approximation that improves with n, so no verdict is given below 20.

`python -m htpf needed 0.05` says how many developments a gap of that size needs. The answer is sobering.

*Breaks when* separate developments share a hidden cause, such as one war behind ten questions.

## 5. Outside view (`baserate.py`)

`hits` out of `cases` becomes `(hits + ½) / (cases + 1)`, the Jeffreys estimate, with a 90% range. Never seen in ten
cases becomes about 5%, not 0%.

To move between time spans it assumes a constant hazard: `1 - (1 - p)^(window / observed)`.
Several reference classes are combined in log-odds. When they are more than 20 points
apart it says so, because then the choice of class is the real question.

*Breaks when* the chance is concentrated on a date, such as an election or a ruling.

## 6. Causal claims (`causal.py`)

Each claim is two bets: B happens with probability `p_if` if A occurs, and `p_if_not` if not.
The opposing view, "A changes nothing", gives both the midpoint. Every settled case adds

    ln( probability under the claim / probability under "changes nothing" )

Cases are added up by mechanism. At odds of 10 to 1 the mechanism is supported or retired.

*Limit:* this tests whether A *predicts* B. A common cause passes it too. That is why each
claim must name its best rival explanation.

## 7. Scenarios (`scenario.py`)

Long stories are tied to signposts that settle soon. Each scenario says how likely each signpost
is, and Bayes' rule moves the probabilities as they settle:

    new weight = prior × Π (probability the scenario gave to what happened)^½

The exponent ½ counts each signpost as half, since signposts of one story overlap. There must
be a scenario called `other`, or the system would become certain of the best of several wrong stories.

## 8. Has the world changed? (`breaks.py`)

Base rates assume the past still applies. A Shiryaev-Roberts detector bets against them in three
ways: too confident, too low, too high. While the base rates are right, an alarm comes on average at most once
in 200 settled questions. An alarm means "look at the reference classes", not "the world has changed".

## 9. Financial markets (`event_study.py`)

**Event study** ([MacKinlay 1997](https://ideas.repec.org/a/aea/jeclit/v35y1997i1p13-39.html)). Over 250 trading days ending ten days before
the event window, fit

    return of the asset = alpha + beta × return of the benchmark

The unexplained part, added up from one day before to three days after the event, is the *abnormal
move*. **Rarity** is how often a stretch of equal length in those 250 days moved as much with
no event. It does not assume a bell curve, which market returns do not follow.

*Breaks when* other news lands in the same five days, or the news leaked weeks before.

**Relative return.** For a market test: the asset's log return minus the benchmark's, from the first
close after registration to the last close by the deadline. If prices stop before the deadline it
refuses to settle.

## 10. Selection (`analysis.py`)

Compares how often picked and passed-over candidates still mattered after 3 and 12 months. Reports
the lead over the mainstream only for picks that did matter.
