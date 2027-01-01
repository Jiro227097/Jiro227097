# Jiro Fujisawa

I led hematology sales teams in Japan. Today I build and test AI and analytics tools for the people who plan sales territories, set incentives and manage marketing budgets.

Every new campaign used to leave me with the same question. **Which visits will we give up to make time for it?**

[Portfolio](https://jiro227097.github.io/Jiro227097/?lang=en) · [日本語](https://jiro227097.github.io/Jiro227097/?lang=ja) · [LinkedIn](https://www.linkedin.com/in/jiro-fujisawa-09b748232/)

## Aomisaki Pharma · Plan the next quarter

**Nine hours to spare, yet 14 sites still need a call.** One region runs out of time after a webinar. Sharing calls across regions covers all 120 requests. It still leaves just 44 first and third visits in the campaign plan, down from 80.

[Run the meeting](https://jiro227097.github.io/Jiro227097/commercial/board.html?lang=en&case=gap) · [日本語で試す](https://jiro227097.github.io/Jiro227097/commercial/board.html?lang=ja&case=gap) · [Reproduce the case](commercial/README.md) · [CI](https://github.com/Jiro227097/Jiro227097/actions/workflows/commercial.yml)

I built a fictional company so sales, marketing and finance could challenge the same plan using synthetic data. [One bug changed my design](commercial/README.md#a-decision-rule-that-failed). Cutting bonuses alone saved ¥1.71m in the simulation and triggered a marketing pilot, even though projected orders never changed. The board now checks campaign economics separately from payroll.

| At the meeting | What I would check |
| --- | --- |
| [Can we fund five hires?](https://jiro227097.github.io/Jiro227097/commercial/board.html?lang=en&case=expand#review) | A 20% webinar cut frees ¥6m. Five more reps cost ¥12.5m in quarterly salary alone. [Redraw territories](https://jiro227097.github.io/Jiro227097/commercial/board.html?lang=en&case=expand#field) and check the [bonus pool](https://jiro227097.github.io/Jiro227097/commercial/board.html?lang=en&case=expand#ic). |
| [Where should the ¥6m go?](https://jiro227097.github.io/Jiro227097/commercial/board.html?lang=en&case=trim#mix) | Compare five channels, downside risk and whether a new mix resembles anything we have observed. |
| [Is contact history useful?](https://jiro227097.github.io/Jiro227097/commercial/board.html?lang=en#activity) | A second week of history lowered log loss overall in all 20 new simulations. After a visit followed by a webinar it helped in 4 of 20 new simulations. [Replay the test](commercial/replication.py). |
| [Can an assistant check my numbers?](https://jiro227097.github.io/Jiro227097/commercial/board.html?lang=en#ask) | Try a supported question in English or Japanese. The [read-only MCP tools](commercial/pai.mjs) call the same engine. The browser runs locally without a language model. |

### Inside the field plan

| Decision | What I tested |
| --- | --- |
| [How do we free up time?](https://jiro227097.github.io/Jiro227097/commercial/?lang=en) · [日本語](https://jiro227097.github.io/Jiro227097/commercial/?lang=ja) | Compare four ways to divide the same hours between first visits, third visits and follow-ups. |
| [Who gets overlooked?](https://jiro227097.github.io/Jiro227097/commercial/?lang=en#coverage) | Start from all sites, including those missing from visit logs. |
| [Should we aim for three visits?](https://jiro227097.github.io/Jiro227097/commercial/?lang=en#visits) | Switch off the effect of contact. A third visit can still look better than a second. |
| [What happens after a webinar?](https://jiro227097.github.io/Jiro227097/commercial/?lang=en#sequence) | Compare contact paths and test whether a second week of history helps a Markov model predict the next state. |
| [Should we move the money?](https://jiro227097.github.io/Jiro227097/commercial/?lang=en#budget) | Backtest a five-channel model and vary the carryover assumption. I would keep the current split and test follow-up first. |

## Engineering studies

I also build **PAI**, a local AI assistant. I time how long it takes to see a patch I can review and check what happens when the model fails. [Move the deadline](https://jiro227097.github.io/Jiro227097/?lang=en#pai) · [Recount 60 attempts](https://github.com/Jiro227097/Jiro227097/blob/main/benchmarks/pai/deadlines.py)

| Project | What I learned |
| --- | --- |
| **[Entity resolution](https://github.com/Jiro227097/branch-match-lab)**<br>[Demo](https://jiro227097.github.io/Jiro227097/?lang=en#match) · [CI](https://github.com/Jiro227097/branch-match-lab/actions/workflows/benchmark.yml) | In a stress test on 800 Japanese branch records, a stricter address rule prevented **7 false matches** but added **134 manual reviews**. Who has time to check them? |
| **[Bayesian marketing mix](https://github.com/Jiro227097/pymc-marketing-mix)**<br>[Demo](https://jiro227097.github.io/Jiro227097/?lang=en#mmm) · [CI](https://github.com/Jiro227097/pymc-marketing-mix/actions/workflows/reproduce.yml) | Only **6 of 51** budget splits fell inside the convex hull of video and social spend in the PyMC training data. I’d pilot a shift in a few regions first. |
| **[Hybrid RAG](https://github.com/Jiro227097/hybrid-rag-lab)**<br>[Demo](https://jiro227097.github.io/Jiro227097/?lang=en#rag) · [CI](https://github.com/Jiro227097/hybrid-rag-lab/actions/workflows/benchmark.yml) | I asked for a cancellation fee and got a **16-hour deadline**. I kept the ranking model and added a check for whether the clause supports the requested fact. |

The [Jev adapter](https://github.com/Jiro227097/branch-match-lab/blob/main/jev.py) is experimental. All matching results use the local model. No live Jev requests were made.

<details>
<summary>PAI on my Mac · Timing, answer quality and citation checks</summary>

One DeepSeek patch passed its final recheck at **89.884 seconds**. I saw the verified change at **120.435 seconds**, just outside my two-minute cutoff. I went back through the other attempts to see how often that happened.

Across **all 53 patches** that reached the screen, the wait after the recheck was **29.08 to 31.08 seconds**. It showed up with all three models. My next measurement would be inside PAI’s cleanup and verification steps. I don’t yet know how much of that wait I can remove safely.

Each setup had one attempt at the same 20 synthetic Python tasks on my Mac. The clock ran from request acceptance to a tested change on screen.

| Ready within | Mistral | DeepSeek | Qwen4 |
|---|---:|---:|---:|
| 2 minutes | **16/20** | 5/20 | 10/20 |
| 3 minutes | **19/20** | 18/20 | 14/20 |
| 5 minutes | 19/20 | **20/20** | 14/20 |

At two minutes, another **11 DeepSeek patches** had already cleared the recheck. By three minutes the gap between Mistral and DeepSeek was down to one. They made the deadline on 17 of the same tasks.

[Follow the timing analysis](https://github.com/Jiro227097/Jiro227097/tree/main/benchmarks/pai#where-did-the-30-seconds-go) · [Run the checks](https://github.com/Jiro227097/Jiro227097/tree/main/benchmarks/pai#recount-the-results) · [CI](https://github.com/Jiro227097/Jiro227097/actions/workflows/pai.yml)

I discarded the 53 changes that reached review. All 60 attempts left the originals intact. I left GLM out because its projected memory use exceeded my limit.

**Answer and retrieval checks**

- **1,020 local trials, including 75 empty answers.** On 259 shared questions, Mistral led Qwen4 by six correct answers (223 vs. 217). Requiring the requested format as well widened that gap to 55 (223 vs. 168).
- **80 fresh retrieval questions.** BGE-M3 with the BGE reranker found the target in the top three on 60/60 answerable questions. The selected citation supported the answer on 50/60. It also offered a citation on seven of the 20 questions with no supporting text.

</details>

<details>
<summary>PAI · Why I held back a patch that passed every public test</summary>

I asked Qwen4 on my Mac to fix a Python function. It had to preserve the order of IDs even when the first row had a missing value. **The patch passed all 11 public tests.** One of six separate checks caught two IDs in reverse order. PAI kept the patch out of review and left the originals unchanged.

[Read the trial notes](https://github.com/Jiro227097/Jiro227097/tree/main/benchmarks/pai) · [Run the checks](https://github.com/Jiro227097/Jiro227097/blob/main/benchmarks/pai/verify.py)

I then tested **four local models with Codex CLI and Claude Code** on one returns task. When PAI handled the tool calls, 7 of 8 configurations passed on the first run and all 8 passed after a separate follow-up. With direct MCP calls, 6 of 8 passed. Both clients stopped before editing with GLM because the arguments failed validation.

</details>

<details>
<summary>Try the Python examples and inspect the timing notes</summary>

- [Who gets the shipment?](https://jiro227097.github.io/Jiro227097/?lang=en#queue) Two implementations agree on 12 units and disagree on who goes first. This synthetic example illustrates the ordering bug. The original disagrees with an independent reference on 288 of 4,681 sequences. The revision agrees on all 4,681.
- [When could I start reading?](https://jiro227097.github.io/Jiro227097/?lang=en#mac) In one earlier observation, a token arrived after 1.59 seconds. Readable text took 91.64 seconds.

From this repository’s root, with Python 3.9+ and the standard library, run

```sh
python3 benchmarks/pai/deadlines.py
python3 benchmarks/pai/deadlines.py --test
python3 benchmarks/pai/deadlines.py --page docs/index.html
python3 benchmarks/pai/results.py --page docs/index.html
python3 pai_order_check.py
python3 benchmarks/pai/verify.py
python3 benchmarks/pai/verify.py --test
```

The [queue example](https://github.com/Jiro227097/Jiro227097/blob/main/pai_order_check.py) runs locally. The verifier recounts the published observations. Raw traces and private tests are excluded.

</details>

## How I work

I decide which question to ask and what would change my mind. I use AI to compare designs, write and test code, and look for counterexamples. The commercial studies use synthetic data. The PAI checks replay recorded results from my Mac. PAI and four other repositories remain private.
