# Aomisaki Pharma · Can a webinar cut fund five hires?

[Open the quarterly decision board](https://jiro227097.github.io/Jiro227097/commercial/board.html?lang=en&case=expand) · [日本語](https://jiro227097.github.io/Jiro227097/commercial/board.html?lang=ja&case=expand) · [Original field study](https://jiro227097.github.io/Jiro227097/commercial/?lang=en)

Taking 20% out of a ¥30m webinar budget frees ¥6m. Moving from 24 to 29 reps and redrawing territories makes room for 286 more routine visits, but adds ¥14.65m in quarterly salary and expected incentives. **I would hold the hires.** The cut also takes one region below its historical webinar spending range, and I don't know how many extra orders those visits would generate.

This is a fictional launch of AM-01. I generated all records and assumptions. The board freezes information at week 156 to plan weeks 157–169. It needs no employer data, patient records or private repositories.

## A decision rule that failed

I found a false positive in my first version. Holding spend, headcount and demand fixed, I capped incentives at target and flattened the pay curve. The simulator saved about ¥1.71m. Expected order volume did not change. A positive total alone had triggered a marketing pilot.

The board now shows each objection, including concurrent ones. Pay changes go to a separate review. Marketing spend must change and the expected gain must be positive both before and after payroll. The plan must also meet the constraints below. The tests include the original failure and a feasible mix that still qualifies for a limited trial.

## Try three decisions

| Question | What to check |
| --- | --- |
| [Hire five reps?](https://jiro227097.github.io/Jiro227097/commercial/board.html?lang=en&case=expand#field) | Compare routine coverage, travel, workload and payroll. Change the bonus curve and check overrun risk. |
| [Reinvest the cut?](https://jiro227097.github.io/Jiro227097/commercial/board.html?lang=en&case=trim#mix) | Adding ¥3m each to regional meetings and professional media leaves no cash for hires. Check historical support before trusting the forecast. |
| [Who calls back?](https://jiro227097.github.io/Jiro227097/commercial/board.html?lang=en&case=gap#ops) | At ¥40m for webinars, plan D leaves 14 sites waiting despite nine unused hours nationally. Enable remote help and all 120 fit. |

The board values the projected change in units at an assumed price and gross margin, adds unspent marketing cash and deducts incremental salary, mean incentives and any assumed cost of displaced campaign visits. Downside risk holds payroll at its mean. Extra routine visits have a separate sensitivity calculation. Counting their value requires an effect independent of the marketing forecast.

A marketing pilot also requires at least five first visits per region, all requests served, spending within historical support, savings covering any expansion payroll, bonus overrun probability at most 50% and positive modeled contribution after costs. I also hold the decision if routine visits fall or a performance response is assumed, because those sales effects have not been estimated. These are decision rules for the exercise.

## Field operations and incentives

[resources.py](resources.py) groups 720 facilities into 72 blocks along four simulated corridors. Each region has three territories. Dynamic programming assigns 18–40 reps, one to five per territory, and optionally moves boundaries across four to eight contiguous blocks per territory. The objective combines potential-weighted unmet visits with a penalty for squared deviations from full workload. Each rep has 118 routine hours including travel. An exhaustive regional search checks the optimizer. The corridors approximate travel.

Incentive estimates use 2,000 common simulations with national, regional and individual shocks. Quotas weight potential at 80% and headcount at 20%. Tilting the first region's target preserves the national total. Entry, slope and cap change payouts around a ¥0.5m target. Any behavioral response is assumed.

[report.py](report.py) keeps a separate 25 campaign hours per region. First visits, third visits and follow-ups take 60, 45 and 30 minutes. Disjoint first and third visit pools require zero and two regular visits respectively in W144–156. Existing customers can qualify. Remote work costs the helping region time and credits the requesting region with coverage. Demand and opt-in are assumptions.

At ¥40m the 120 requests exceed plan A's capacity of 60. Plan D cuts first and third visits from 40 each to 20 and 24. With uniform demand all 120 fit locally. [Concentrate requests in region one](https://jiro227097.github.io/Jiro227097/commercial/?lang=en&plan=regional) to see the gap.

## Which sites would I contact?

Of 248 sites without a known order at W156, 77 had no regular visit in W144–156. Only 36 had no activity at all. I'd check the logs and permission first.

- **Frequency.** [field.py](field.py) freezes eligibility at ten quarterly cutoffs. A late earlier order leaves the site in the denominator but cannot count as a new order next quarter. [journey.py](journey.py) smooths first-order rates across zero to four-plus visits with a penalized logistic curve by site type, region and period. Turn off contact effects and interest still drives both targeting and orders.
- **Timing.** The quarterly comparison anchors on the earliest eligible webinar and checks the same professional for a visit within two weeks before and follow-up within two weeks after. A separate six-week life table tracks competing first events after a webinar — same-person follow-up, site first order or repeat webinar. This avoids grouping sites by a future event. Neither analysis identifies the best day to call.
- **Targeting.** A separate synthetic trial randomizes an extra remote offer with probability ½ across the 248 sites. Both arms keep routine service. Newly simulated 13-week outcomes give an intention-to-treat risk difference with a Newcombe interval. Four-fold cross-fitting and augmented inverse-probability weighting compare 60 offers allocated by estimated uplift, baseline risk or chance. Intervals omit ranking uncertainty. This exercise uses hypothetical response probabilities.

### Does a second week of history help?

[Explore the Markov chain](https://jiro227097.github.io/Jiro227097/commercial/?lang=en#sequence) · [Model](sequence.py) · [Independent expanded-chain test](test_sequence.py)

The weekly facility state spans professionals. It records no contact, visit, webinar, follow-up or first order. First order takes priority and is absorbing. I fit zero-, one- and two-week memory models on W3–109, freeze at W113 and replay W114–152 after four weeks for corrections. First-order rows add half a count per destination. Second-order rows shrink toward the first-order row with weight ten. The demo withholds unseen pairs.

On 11,015 held-out transitions, a second week lowers next-state log loss from 0.7404 to 0.6967. The 13-week first-order Brier score barely changes, from 0.07602 to 0.07586 across 881 site-quarters, integrating over future paths. Both scores favor lower values.

**The overall gain is misleading for a visit followed by a webinar.** Across 20 simulator seeds the second-order model wins overall 20 times but only three times for that sequence. In seed 2027, contact-free current weeks account for 98.9% of the net gain. The subgroup audit is exploratory. Its 95% intervals use 2,000 paired facility resamples conditional on the fitted model and calendar.

## Marketing investment

[Original budget study](https://jiro227097.github.io/Jiro227097/commercial/?lang=en#budget) · [Weekly model](mix.py) · [Board forecasts and sampler check](invest.py)

The reference allocation in ¥m is 30 webinars, 25 regional meetings, 20 professional media, 5 email and 20 on-demand. I fit regional units over W53–152 with region, trend, annual seasonality and five saturating spend terms at 50% weekly carryover. Three 13-week tests use observed spend and compare with controls alone.

The original study tested 11 mixes from ¥30m to ¥40m in webinars. All ten increases projected fewer units. At ¥35m, refitting with 25%, 50% or 75% carryover gave −934, −1,376 or −1,806 units. These are sensitivity runs. The board adds cuts below ¥30m.

The board accepts ¥90m–100m and searches whole-million allocations totaling ¥100m subject to channel floors. Rank by expected change in units or its posterior fifth percentile. A mix must stay within regional channel ranges and pass a nearest-window check on standardized 13-week spend vectors. The distance cutoff is the historical 95th percentile of regional maxima from non-overlapping comparisons.

The original study uses paired posterior draws. The board uses analytic Student-t contrasts for the same conjugate model. The 90% intervals describe changes in expected volume conditional on fixed response shapes and independent Gaussian errors. They exclude future observation noise and model selection uncertainty. Marginal returns are associations.

Before reallocating I would randomize an extra follow-up offer within region, serve existing requests in both arms, compare first orders by assignment at 13 weeks and track displaced visits against a prespecified break-even point.

## A test on fresh simulations

I chose a rule after inspecting the first 20 seeds. Use two weeks of history only if the latest week has no contact. I fixed that rule before generating 20 more panels with seeds 3101–3120. The fit and scoring weeks stayed the same. Each panel gets equal weight. A win means two weeks beat one on next-week log loss. Lower scores are better.

| Cohort | Transitions | One week | Two weeks | Switch | Wins |
| --- | ---: | ---: | ---: | ---: | ---: |
| All transitions | 235,490 | 0.71652 | 0.67111 | 0.67221 | 20/20 |
| Visit → webinar | 4,697 | 1.23209 | 1.24239 | 1.23209 | 4/20 |

The median reduction in log loss was +0.04562 overall (interquartile range +0.04445 to +0.04783) and −0.01025 after a visit followed by a webinar (−0.01835 to −0.00166). The five-state Brier score gave the same win counts. The switch lost to the two-week model overall on every fresh panel. In the subgroup, it equals one week by construction.

[Replication code](replication.py) independently fits from transition counts and checks its aggregate metrics against event-level scoring. It also reports the gap between predicted and observed first-order incidence next week. These results describe finalized records under one generator. They leave prospective performance and real-world lift open.

## Reproduce from the repository root

Use a fresh Python 3.11 environment and Node.js 20+.

```sh
python -m pip install numpy==2.3.5
python -m unittest discover -s commercial
python commercial/report.py
python commercial/board.py
python commercial/replication.py --check
node commercial/check.mjs
node commercial/pai.mjs --test
```

[generate.py](generate.py) builds the seed-2027 ledger. The Python checks regenerate the data embedded in the [field study](../docs/commercial/index.html) and [board](../docs/commercial/board.html). [Node checks](check.mjs) exercise their calculations without a browser.

Export into a new or empty directory. The snapshot includes facilities, 1,440 professional IDs, contact events, regional weekly channel spending and the latest visible order version per facility-week with its `as_of` week. Rerun the generator for superseded versions. Latent interest and true first-order dates stay in a separate audit table.

```sh
python commercial/report.py --export out/w156
```

The fresh-seed experiment has its own `replication` constant in the board. The Node checks rerun the experiment and compare the complete payload and the table above. Review changes to this experiment independently of the W156 snapshot.

To intentionally refresh embedded results, run `python commercial/report.py --write` and `python commercial/board.py --write`, review both diffs and repeat the checks.

For an independent PyMC check, use a separate environment.

```sh
python -m pip install numpy==2.3.5 pymc==5.26.1 arviz==0.22.0
python commercial/invest.py --pymc
```

Four NUTS chains with 1,000 warmup and 1,200 retained draws each check coefficient, baseline and budget-contrast means and standard deviations against the analytic posterior. The script also checks divergences, R-hat and effective sample sizes. Sampling results can vary.

## Local tools for PAI

[pai.mjs](pai.mjs) runs the board's calculations locally. Test a supported question or configure a client for MCP over stdio using an absolute path.

```sh
node commercial/pai.mjs --ask 'Fund five hires' en
node commercial/pai.mjs --ask '今の案' ja '{"staff":29}'
```

```json
{"mcpServers":{"aomisaki":{"command":"node","args":["/absolute/path/to/Jiro227097/commercial/pai.mjs"]}}}
```

- `aomisaki_compare` accepts structured settings such as `{"input":{"staff":29,"align":true,"budget":[24,25,20,5,20]}}`.
- `aomisaki_ask` accepts `{"question":"Fund five hires","lang":"en"}` with optional `input`. It recognizes fixed English and Japanese prompts and declines unsupported questions.

The comparison JSON includes a `replay` object. Send it as `input` to repeat the calculation. I also tested tool discovery and replay with the Python MCP client (2.4.1) over stdio.

Use only the trusted board shipped here. Node's VM executes its JavaScript. The adapter makes no model or network calls. Protocol and calculation tests do not verify live integration with PAI on a Mac.

## Separate experiments

My [PyMC study](https://github.com/Jiro227097/pymc-marketing-mix) estimates response curves on another dataset. [Entity resolution](https://github.com/Jiro227097/branch-match-lab), [retrieval](https://github.com/Jiro227097/hybrid-rag-lab) and [PAI checks](../benchmarks/pai/) document matching, citations and AI-assisted changes. Their results stay separate from this case.
