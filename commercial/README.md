# Who calls back after the webinar?

[Try the quarterly plan](https://jiro227097.github.io/Jiro227097/commercial/?lang=en)

I gave four regional teams 25 hours each and a shared marketing budget of ¥100m for the quarter. At ¥40m for webinars, the default scenario calls for 120 follow-ups. The current visit plan leaves time for 60.

Try plan D. All 120 fit. Now concentrate demand in the first region. The national total still fits, but 14 sites lose their follow-up unless other regions help. That's the conversation I'd want to have before moving the money.

[Recreate the 14-site gap](https://jiro227097.github.io/Jiro227097/commercial/?lang=en&plan=regional) · [Explore the contact sequence](https://jiro227097.github.io/Jiro227097/commercial/?lang=en#sequence) · [Test the budget](https://jiro227097.github.io/Jiro227097/commercial/?lang=en#budget)

This is a fictional pharma launch for one product, AM-01. I generated every record. No employer data, patient records or private repositories are needed.

## Reproduce the case

Run from the repository root with Python 3.11 in a fresh environment and Node.js.

```sh
python -m pip install numpy==2.3.5
python -m unittest discover -s commercial
python commercial/report.py
node commercial/check.mjs
```

The Python report regenerates the case from seed 2027 and compares it with the JSON embedded in [the page](../docs/commercial/index.html). Node checks the page logic without a browser. For an audit, export to a new or empty directory. To intentionally refresh the embedded results, run the second command and review the diff.

```sh
python commercial/report.py --export out/w156
python commercial/report.py --write
```

## What could I know at week 156?

[generate.py](generate.py) creates five observable tables. The export keeps the latest visible order version for each facility and week. To reconstruct earlier decisions, rerun the generator. The export has lost the superseded versions.

| CSV | Grain and fields |
| --- | --- |
| facilities | 720 facility IDs with region, territory, rep, type and size |
| hcps | 1,440 simulated professional IDs, one facility each |
| contacts | One event per ID, with week, facility, professional, activity and minutes |
| marketing | Yen spent per region, week and channel |
| orders | Units per facility and week, with the week each version became visible (`as_of`) |

I keep underlying interest and first-order dates in a separate simulator table for audits. The application never reads it. The quarter to plan is weeks 157–169. Its realized outcomes stay out of the report.

## What changes my decision?

**Who is missing?** Of the 248 facilities without a known order at W156, 77 have no regular visit on record over W144–156. Only 36 have no recorded activity of any kind. I would check the logs with the regional teams before putting those sites on a new list. Neither count establishes permission to follow up.

**Can we do the work?** [report.py](report.py) reserves disjoint groups for first visits, third visits and follow-ups. I assign first and third visits to sites with zero or two visits in the preceding 13 weeks, respectively. Existing customers can qualify. The page charges 60, 45 and 30 minutes respectively. A region doing remote work pays the time cost. The requesting region gets the coverage. Follow-up demand and opt-in are scenario assumptions.

**Does a third visit earn its place?** [field.py](field.py) freezes the facilities with no known order at ten quarterly cutoffs. If an earlier order arrives late, I retain the facility in that denominator but exclude the order from next quarter's first orders. For sequences, I anchor on the earliest eligible webinar and check the same professional for a visit up to two weeks before and a follow-up up to two weeks after. I resample whole facilities 2,000 times for 95% intervals. Try turning off contact effects. Interest still drives targeting and ordering. A difference between groups cannot tell me what an extra visit would cause.

**What does the sequence predict?** [sequence.py](sequence.py) compares models with zero, one or two weeks of memory. For a site with no previous order, the weekly state is no contact, visit, webinar, follow-up or first order. First order takes priority over contact in the same week and is absorbing. This weekly view follows the facility across professionals. The separate quarterly comparison above stays with the same person.

I fit transition counts on W3–109, freeze at W113 and score W114–152 with four weeks allowed for corrections. These are replays of closed weeks. A one-week prediction uses completed history only, so there is no claim of predicting an order before a late report arrives. Each first-order row adds half a count per destination. Each second-order row shrinks toward its first-order row with a weight of ten observations. The demo withholds unobserved pairs.

The second week of history improves next-state log loss from 0.7404 to 0.6967 across 11,015 transitions. It barely moves the 13-week first-order Brier score from 0.07602 to 0.07586 on 881 site-quarters. Both errors are lower-is-better. The 13-week calculation sums over future paths without peeking at intervening events. For tests, [an independent expanded chain](test_sequence.py) recalculates the same probabilities. These scores do not establish incremental sales.

**Would I shift the money?** [mix.py](mix.py) compares 11 allocations over 13 weeks with the same spending history. I fit weekly regional units on region, trend, annual seasonality and five saturating spend terms with fixed 50% weekly carryover. Orders close after four weeks, so the final fit uses weeks 53–152. Three 13-week tests use actual spend and compare against the same controls without spend.

The 90% intervals use paired draws from a conjugate Bayesian linear model. They cover differences in expected volume, conditional on fixed response shapes and independent Gaussian errors. I compare each region's 13-week average spend vector with its nearest historical window. I flag plans if the largest standardized distance exceeds the 95th percentile of historical maxima from non-overlapping comparisons, or if any channel falls outside its regional range. Changing the visit plan only changes capacity. I have no estimate of incremental orders from those calls.

**How fragile is that decision?** I would keep the current ¥30m webinar allocation for now. All ten increases project fewer units in the reference model. A move to ¥35m has a modeled mean change of −934, −1,376 or −1,806 units when I refit with 25%, 50% or 75% weekly carryover. The magnitude depends on the assumed persistence. These are separate sensitivity runs, not posterior probabilities over carryover. Cuts below ¥30m were not tested.

Before moving money I would test an extra offer of follow-up within two weeks, randomizing eligible sites within region and serving existing requests in both groups. I would compare first orders after 13 weeks by assignment, record displaced visits and hold expansion until it clears a prespecified break-even point. No such trial has been run.

## Separate experiments

My [PyMC study](https://github.com/Jiro227097/pymc-marketing-mix) estimates response curves on another dataset. [Entity resolution](https://github.com/Jiro227097/branch-match-lab), [retrieval](https://github.com/Jiro227097/hybrid-rag-lab) and [PAI checks](../benchmarks/pai/) document how I test matching, citations and AI-assisted changes. Their results stay separate from this case.
