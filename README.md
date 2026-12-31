# Jiro Fujisawa

I started as a medical rep and later led hematology sales teams in Japan. Today I work in Commercial Operations in healthcare. I build tools for decisions I used to make in the field, and a local AI assistant called **PAI** that helps me with code.

[Try the demos](https://jiro227097.github.io/Jiro227097/?lang=en) · [日本語で見る](https://jiro227097.github.io/Jiro227097/?lang=ja) · [LinkedIn](https://www.linkedin.com/in/jiro-fujisawa-09b748232/)

### Can the field team keep up if we run more webinars?

As a sales manager, I wanted to know which visits we would have to give up. In this fictional pharma case, you have **100 extra field hours** and **¥100 million** to spend next quarter. Move the budget, change the visit plan and see which regions run out of time. Then check how a third visit can look useful even when I switch off its effect in the simulator.

[Try the decision](https://jiro227097.github.io/Jiro227097/commercial/?lang=en) · [日本語で試す](https://jiro227097.github.io/Jiro227097/commercial/?lang=ja) · [Rebuild the synthetic case](commercial/README.md)

| A question I wanted to answer | Try it | Inspect the work |
|---|---|---|
| Who gets left out of a sales visit report? | [Plan a day in the field](https://jiro227097.github.io/Jiro227097/?lang=en#crm) | [Why the denominator matters](https://jiro227097.github.io/Jiro227097/?lang=en) |
| Would I move budget from social to video? | [Change the allocation](https://jiro227097.github.io/Jiro227097/?lang=en#mmm) | [PyMC model and backtests](https://github.com/Jiro227097/pymc-marketing-mix) |
| When can I actually review an AI patch? | [Move the deadline](https://jiro227097.github.io/Jiro227097/?lang=en#pai) | [Recount 60 attempts](https://github.com/Jiro227097/Jiro227097/blob/main/benchmarks/pai/deadlines.py) |

## The tests were done. Why was I still waiting?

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

### Two more checks I care about

- **1,020 local trials, including 75 empty answers.** On 259 shared questions, Mistral led Qwen4 by six correct answers (223 vs. 217). Requiring the requested format as well widened that gap to 55 (223 vs. 168).
- **80 fresh retrieval questions.** BGE-M3 with the BGE reranker found the target in the top three on 60/60 answerable questions. The selected citation supported the answer on 50/60. It also offered a citation on seven of the 20 questions with no supporting text.

<details>
<summary>Earlier experiments · A patch that passed all 11 public tests and still failed</summary>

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

## Selected engineering projects

These three Python studies use synthetic data. Each repository includes the generator, tests and instructions to reproduce the results.

| Project | What I learned |
| --- | --- |
| **[Entity resolution](https://github.com/Jiro227097/branch-match-lab)**<br>[Demo](https://jiro227097.github.io/Jiro227097/?lang=en#match) · [CI](https://github.com/Jiro227097/branch-match-lab/actions/workflows/benchmark.yml) | In a stress test on 800 Japanese branch records, a stricter address rule prevented **7 false matches** but added **134 manual reviews**. Who has time to check them? |
| **[Bayesian marketing mix](https://github.com/Jiro227097/pymc-marketing-mix)**<br>[Demo](https://jiro227097.github.io/Jiro227097/?lang=en#mmm) · [CI](https://github.com/Jiro227097/pymc-marketing-mix/actions/workflows/reproduce.yml) | Only **6 of 51** budget splits fell inside the convex hull of video and social spend in the PyMC training data. I’d pilot a shift in a few regions first. |
| **[Hybrid RAG](https://github.com/Jiro227097/hybrid-rag-lab)**<br>[Demo](https://jiro227097.github.io/Jiro227097/?lang=en#rag) · [CI](https://github.com/Jiro227097/hybrid-rag-lab/actions/workflows/benchmark.yml) | I asked for a cancellation fee and got a **16-hour deadline**. I kept the ranking model and added a check for whether the clause supports the requested fact. |

The [Jev adapter](https://github.com/Jiro227097/branch-match-lab/blob/main/jev.py) is experimental. All matching results use the local model. No live Jev requests were made.

---

### What I decide and where I use AI

I set the review rules. For example, a patch can pass every public test and still put the wrong customer first. I keep a separate ordering check and hold the change if it fails. [Try the two implementations](https://jiro227097.github.io/Jiro227097/?lang=en#queue).

I use AI assistants to compare designs, implement code, run tests and look for counterexamples. The three studies above include runnable code and synthetic data. The public PAI tools let you check the recorded results. PAI itself and four other repositories are private.
