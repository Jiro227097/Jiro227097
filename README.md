# Jiro Fujisawa

**Applied AI & Commercial Analytics** · [Interactive portfolio](https://jiro227097.github.io/Jiro227097/) · [日本語](https://jiro227097.github.io/Jiro227097/?lang=ja)

I led hematology sales teams in Japan. Now I work in Commercial Operations in healthcare, building the tools I wanted when I had to [plan field visits](https://jiro227097.github.io/Jiro227097/?lang=en#crm) and allocate a marketing budget.

## How long would you wait for an AI patch?

I built **PAI**, a local AI assistant on my Mac. I gave three models the same 20 Python repairs, one attempt each. I stopped the clock when a tested diff was ready for me to review.

| Ready within | Mistral | DeepSeek | Qwen4 |
|---|---:|---:|---:|
| 2 minutes | **16/20** | 5/20 | 10/20 |
| 3 minutes | **19/20** | 18/20 | 14/20 |
| 5 minutes | 19/20 | **20/20** | 14/20 |

**One extra minute cut an 11-patch gap to one.** The last difference came down to a test Mistral wrote for its own patch. Both implementations passed the fixed checks. I’d inspect that test before picking a winner.

[Change the deadline](https://jiro227097.github.io/Jiro227097/?lang=en#pai) · [日本語で試す](https://jiro227097.github.io/Jiro227097/?lang=ja#pai) · [Methods and limits](https://github.com/Jiro227097/Jiro227097/tree/main/benchmarks/pai) · [Recount the results in Python](https://github.com/Jiro227097/Jiro227097/blob/main/benchmarks/pai/results.py)

Across 60 attempts on synthetic tasks, 53 reached review. All 60 left the originals unchanged. The study ended before approval. GLM stayed unloaded under my memory limit.

Two other findings changed what I check before using an answer.

- **1,020 local responses.** On 259 shared content questions, Mistral led Qwen4 by six. Requiring the requested format as well widened that gap to 55.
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

I choose the problems, write the acceptance criteria and decide what to ship. AI assistants help me compare designs, implement them and look for counterexamples. The three studies above are public. Five other repositories, including PAI itself, remain private.
