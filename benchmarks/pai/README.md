# A patch passed all 11 public tests. I kept it out of review.

I build PAI, a local assistant on my Mac. I wanted a coding agent to propose changes without writing to the original files. I also wanted to know exactly which test stopped a change. Here is a case where those two choices mattered.

[Walk through the results](https://jiro227097.github.io/Jiro227097/?lang=en#pai) · [日本語で試す](https://jiro227097.github.io/Jiro227097/?lang=ja#pai) · [Inspect the records](verify.py)

## The row I couldn't afford to lose

Think of a shipping queue. The first request reserves a place. A later correction replaces the quantity.

| Event | Customer | Quantity |
| --- | --- | ---: |
| Request | B | Pending |
| Request | A | 3 |
| Confirmation | B | 7 |
| Correction | A | 5 |

Drop incomplete rows before recording the order and A gets the shipment. Record the first appearance first and B gets it. Both versions report **12 units**. Even the totals by customer agree.

This is a [synthetic illustration](https://jiro227097.github.io/Jiro227097/?lang=en#queue). The [Python example](../../pai_order_check.py) checks 4,681 possible input sequences against an independent implementation. It runs without a model.

### What happened in the actual run

On a different synthetic Python task, Qwen4-35B-A3B through Codex CLI proposed a change that filtered missing values too early. Two IDs swapped places.

| Check | Recorded outcome |
| --- | --- |
| Public suite | 11 of 11 passed |
| Separately maintained suite | 5 of 6 passed |
| Eligible for review | No. The internal proposal remained on record. |
| Candidate output | No patch in the designated output. The original files were unchanged according to the task record. |

The model missed a requirement. PAI caught that error. One case tells me very little about the rate at which a bad change slips through or a good one gets blocked. I keep this case as a regression test. Solving it again would not count as solving a new problem.

## Four local models, two clients, two ways to call a tool

I used one synthetic returns aggregation task across 16 configurations. In one path, PAI handled the client's structured output. In the other, the client called a local Model Context Protocol (MCP) tool over stdio. The same model could complete one path and get stopped on the other.

| Model | PAI · Codex CLI | PAI · Claude Code | MCP · Codex CLI | MCP · Claude Code |
| --- | --- | --- | --- | --- |
| Qwen4-35B-A3B | Hold → pass | Pass | Pass | Pass |
| DeepSeek V4 Flash | Pass | Pass | Pass | Pass |
| Mistral 5 Nano Preview | Pass | Pass | Pass | Pass |
| GLM-5.3-Flash | Pass | Pass | Rejected → rejected | Rejected → rejected |

**Read each arrow as a separate run.** An initial hold remains a hold. A pass means the end-to-end review check was verified. Owner approval and saving were outside the trial.

- **PAI mediated.** 7/8 verified on the first attempt. Qwen4 with Codex passed the separate checks and reached review, but the end-to-end check remained unconfirmed. A separate trial brought coverage to 8/8.
- **Direct MCP.** All eight combinations discovered the tools. Six completed the round trip. Both GLM clients failed argument validation before editing. I tried both again on a follow-up build with the same outcome. The records do not isolate the offending field.

I would use the mediated path for this task and leave direct GLM editing disabled until I can reproduce the argument mismatch. These results measure integration coverage on one task. They cannot tell me which model writes better code.

<details>
<summary>Execution conditions and limits</summary>

One model loaded at a time on an Apple Silicon Mac. The integration runs requested HIGH, a 32K context and an 8,192-token generation limit. The effective reasoning setting was unconfirmed on Qwen4 and DeepSeek. Client versions were Codex CLI 0.180.0-alpha.5.1 and Claude Code 2.1.332.

| Model | Recorded quantization |
| --- | --- |
| Qwen4 | Q4_K Routed BF16 |
| DeepSeek | IQ2_XXS mixed Q2 |
| Mistral | Q8_0 and MXFP4 |
| GLM | IQ2_XXS and Q2_K |

In the script, `elapsed_ms` covers each trial end to end. It cannot substitute for time to first text or time to verified review. `edits` counts edited candidates. The two GLM follow-ups used a revised build. The Qwen4 follow-up was a separate session.

</details>

## Three different clocks

1. **Switching.** In a seven-turn chat carrying a short code across four models, six switches took a nearest-rank p50 of **10.567 s** and a maximum of **21.881 s** from request to model ready. Initial startup, generation and rendering are excluded.
2. **Body arrival.** In an earlier study, I counted the first non-whitespace text received. The percentages below use every scheduled request. The percentiles cover only those with text.
3. **Reading.** In a separate [on-screen observation](https://jiro227097.github.io/Jiro227097/?lang=en#mac), a token arrived after **1.59 s**. I waited **91.64 s** for readable text.

| Earlier study | Within 30 s | Later | No body | Measured n | p50 / p95 (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen4 | 285/340 (83.8%) | 31 | 24 | 316 | 2.369 / 41.475 |
| DeepSeek | 267/340 (78.5%) | 40 | 33 | 307 | 4.464 / 102.664 |

A quick answer can be wrong. A missing answer has no measured arrival time. I keep both facts in mind when reading these numbers.

## Recount the published results

Save [verify.py](verify.py) and use Python 3.9+ with the standard library. From this directory, run

```sh
python3 verify.py
python3 verify.py --test
python3 verify.py --json
```

The script includes the patch summary, 19 integration trials, six switches and two historical response summaries. It checks the planned trial keys, outcomes, timings and denominators. Tests inject missing rows, duplicates, invalid counts and contradictory results. The JSON output supplies the interactive charts.

The public data is a redacted extract. You can recalculate coverage, switch statistics and response counts. The body percentiles are recorded summaries. The raw model traces, private checks and PAI source stay private, so this cannot reproduce inference or independently authenticate the device logs.

I set the acceptance criteria and decided which changes could reach review. AI assistants helped me design the checks, implement them and look for counterexamples.
