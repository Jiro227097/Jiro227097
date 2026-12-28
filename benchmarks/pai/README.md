# How long would you wait for an AI patch?

I built PAI, a local assistant on my Mac, to propose Python changes for human review. My first question was how often it could fix a bug. Then I tried setting a deadline.

**At two minutes, Mistral had 16 patches ready and DeepSeek had five. At three minutes the gap was one. By five minutes DeepSeek was one ahead.** Each clock starts with a single request. The counts cover the same 20 tasks with each setup.

[Change the deadline](https://jiro227097.github.io/Jiro227097/?lang=en#pai) · [日本語で試す](https://jiro227097.github.io/Jiro227097/?lang=ja#pai) · [Data and Python checks](results.py) · [CI](https://github.com/Jiro227097/Jiro227097/actions/workflows/pai.yml)

## Recount the results

Run [results.py](results.py) from this directory with Python 3.9+ and the standard library. All 42 aggregate rows are embedded in the file, grouped by task category, question domain or retrieval path.

```sh
python3 results.py
python3 results.py --csv repairs
python3 results.py --csv answers
python3 results.py --csv retrieval
python3 results.py --page ../../docs/index.html
```

The last command checks the chart data in a repository checkout. The script validates task counts, cumulative deadlines and outcome partitions. With authorized access to the private study archive, passing its path as an argument recalculates the rows from three ledgers. Public counts alone cannot authenticate the original runs or repeat the private grading. The prompts, patches, hidden tests and individual traces remain private.

## 1 · When could a reviewer inspect a patch?

| Configuration | Within 120 s | Within 180 s | Within 300 s | Within 600 s | Fixed checks passed / judged |
|---|---:|---:|---:|---:|---:|
| Qwen4 | 10/20 | 14/20 | 14/20 | 14/20 | 17/17 |
| DeepSeek | 5/20 | 18/20 | 20/20 | 20/20 | 20/20 |
| Mistral | 16/20 | 19/20 | 19/20 | 19/20 | 20/20 |

The same 20 synthetic Python tasks ran through Codex CLI and PAI with Lima isolation, once each. Timing spans acceptance through model load, isolated tests, reapplication to a clean copy and a verified diff on a test panel. Each deadline counts cumulative deliveries. The experiment ended before user approval or saving.

**57 passed fixed checks, 53 reached review.** Four passed the four public and seven separate checks but failed the proposed additional tests. Three lacked functional verdicts due to invalid proposals (2) or missing resource-limit evidence (1). No confirmed incorrect patch was available to estimate the false-acceptance rate. I revised the monitor and kept the original hold. The missing evidence does not establish that a limit was exceeded. GLM stayed unloaded under the memory policy in both generation studies.

**What decided the last patch?** Both setups passed the fixed tests on task I03. Mistral’s proposal failed an extra test it supplied. The counts alone cannot tell me whether the test or the implementation was wrong. I would inspect that pair before changing the acceptance rule.

All 60 attempts left the originals unchanged. Each task had one attempt per configuration. A one-task lead on this sample is too small to justify a general quality ranking.

## 2 · Was the answer usable as delivered?

| Configuration | Content | Format | Both | Code | Empty | Text within 30 s |
|---|---:|---:|---:|---:|---:|---:|
| Qwen4 | 217/259 | 252/339 | 168/259 | 30/30 | 24/340 | 285/340 |
| DeepSeek | 206/259 | 286/339 | 203/259 | 30/30 | 33/340 | 267/340 |
| Mistral | 223/259 | 321/339 | 223/259 | 30/30 | 18/340 | 280/340 |

Each configuration saw the same 340 questions. Content covers GPQA Diamond, MMLU-Pro, AIME 2025, custom statistics and ML, and Japanese comprehension and translation. Format also covers IFEval and a HumanEval+ subset. One flawed custom item remains in timing only. Code success required all 32 fixed cases per item. Zero eligible items means the metric is inapplicable. Text means the first non-whitespace answer received by the harness. Missing answers stay in the 30-second denominator.

Local DS4/Metal on Apple Silicon. Requested HIGH, 32,768 context and 8,192 generated tokens including reasoning. Qwen4-35B-A3B and DeepSeek V4 Flash Q2 contributed 680 earlier responses. Mistral 5 Nano Preview added 340. Quantization, prompts, builds and transport differed. The earlier engine did not report equivalent effective-mode telemetry. The local rubric and these small subsets limit comparisons to the tested configurations.

Qwen4 had six fewer correct answers than Mistral, yet 55 fewer answers met both requirements. Of its 49 correct answers that missed the format rule, 36 failed only because of bold markup. For a human reader I would report content separately. For a strict parser I would check both.

## 3 · Did a high search rank produce the right citation?

Four encoders and three reranking choices were screened with dense and hybrid retrieval. Six preselected paths including controls were checked on fresh synthetic questions. Each saw 60 answerable questions (23 across English and Japanese, 37 within Japanese) and 20 unsupported ones.

**BGE-M3 with the BGE reranker found the target in the top three 60/60 times.** The selector quoted the right evidence 50 times, gave 5 incorrect citations and abstained 5 times. It also gave 7 citations on unsupported questions. That makes 12 wrong out of 62 citations shown. The stock path also had 12 wrong, out of 55 shown.

| Configuration | Target in top 3 | Correct evidence | Refused correctly | Wrong / shown |
|---|---:|---:|---:|---:|
| E5 · original | 59/60 | 43/60 | 14/20 | 12/55 |
| E5 · hybrid | 59/60 | 41/60 | 13/20 | 18/59 |
| M3 · dense | 59/60 | 48/60 | 13/20 | 12/60 |
| M3 + BR · dense | 60/60 | 50/60 | 13/20 | 12/62 |
| M3 + QR · dense | 60/60 | 50/60 | 13/20 | 12/62 |
| Q06 + QR · dense | 60/60 | 50/60 | 15/20 | 10/60 |

On cross-language questions, correct evidence rose from 12/23 on the original path to 18/23 with M3 + BR. I would check the source before using a citation. The production index is unchanged.

- Arm names give encoder, reranker and search view. E5 is multilingual-e5-small, M3 is BGE-M3, Q06 is Qwen3-Embedding-0.6B. BR is BGE-Reranker-v2-m3, QR is Qwen3-Reranker-0.6B, off skips reranking.
- Correct evidence required the designated source, page and target text. The cross-language and Japanese columns partition correct citations.
- The stock path uses its own extraction rules and includes process startup. Other times sum measured resident stages per question. The median uses the lower middle value. A cold-to-resident speedup claim would mix timing regimes.

---

## Earlier trials · A patch passed all 11 public tests. I kept it out of review.


I build PAI, a local assistant on my Mac. I wanted a coding agent to propose changes without writing to the original files. I also wanted to know exactly which test stopped a change. Here is a case where those two choices mattered.

[Walk through the results](https://jiro227097.github.io/Jiro227097/?lang=en#pai) · [日本語で試す](https://jiro227097.github.io/Jiro227097/?lang=ja#pai) · [Inspect the records](verify.py)

### The row I couldn't afford to lose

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

### Four local models, two clients, two ways to call a tool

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

### Three different clocks

1. **Switching.** In a seven-turn chat carrying a short code across four models, six switches took a nearest-rank p50 of **10.567 s** and a maximum of **21.881 s** from request to model ready. Initial startup, generation and rendering are excluded.
2. **Body arrival.** In an earlier study, I counted the first non-whitespace text received. The percentages below use every scheduled request. The percentiles cover only those with text.
3. **Reading.** In a separate [on-screen observation](https://jiro227097.github.io/Jiro227097/?lang=en#mac), a token arrived after **1.59 s**. I waited **91.64 s** for readable text.

| Earlier study | Within 30 s | Later | No body | Measured n | p50 / p95 (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen4 | 285/340 (83.8%) | 31 | 24 | 316 | 2.369 / 41.475 |
| DeepSeek | 267/340 (78.5%) | 40 | 33 | 307 | 4.464 / 102.664 |

A quick answer can be wrong. A missing answer has no measured arrival time. I keep both facts in mind when reading these numbers.

### Recount the earlier trial records

Save [verify.py](verify.py) and use Python 3.9+ with the standard library. From this directory, run

```sh
python3 verify.py
python3 verify.py --test
python3 verify.py --json
```

The script includes the patch summary, 19 integration trials, six switches and two historical response summaries. It checks the planned trial keys, outcomes, timings and denominators. Tests inject missing rows, duplicates, invalid counts and contradictory results. The JSON output supplies the interactive charts.

The public data is a redacted extract. You can recalculate coverage, switch statistics and response counts. The body percentiles are recorded summaries. The raw model traces, private checks and PAI source stay private, so this cannot reproduce inference or independently authenticate the device logs.

I set the acceptance criteria and decided which changes could reach review. AI assistants helped me design the checks, implement them and look for counterexamples.
