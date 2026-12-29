# How long would you wait for an AI patch?

A DeepSeek patch missed my two-minute cutoff by **435 ms**. The last test recheck had finished **over 30 seconds earlier**. To see what I was waiting for, I went back through the same 60 attempts and counted how many had reached each stage.

[Change the deadline](https://jiro227097.github.io/Jiro227097/?lang=en#pai) · [日本語で試す](https://jiro227097.github.io/Jiro227097/?lang=ja#pai) · [60 timings](deadlines.py) · [42 aggregate rows](results.py) · [CI](https://github.com/Jiro227097/Jiro227097/actions/workflows/pai.yml)

## Recount the results

From this directory, use Python 3.9+ with no additional packages. [deadlines.py](deadlines.py) includes anonymous elapsed times and outcomes. Each row gives a configuration index, a shared task number, seconds to CLI response validation, final test recheck and review display, then the outcome. A missing event stays missing. The separate cleanup intervals cover the 17 cases waiting for display at 120 seconds.

```sh
python3 deadlines.py
python3 deadlines.py --test
python3 deadlines.py --page ../../docs/index.html
```

The checks reject missing or duplicate attempts, inverted clocks and inconsistent stop records. They test the inclusive deadline and compare the embedded portfolio data with the Python table. The page check also verifies the Japanese and English cleanup totals. It sums the intervals before rounding to the precision shown. Use `--json` to export the display data.

[results.py](results.py) covers the three studies below. All 42 aggregate rows are embedded in the file, grouped by task category, question domain or retrieval path.

```sh
python3 results.py
python3 results.py --csv repairs
python3 results.py --csv answers
python3 results.py --csv retrieval
python3 results.py --page ../../docs/index.html
```

The last command checks the chart data in a repository checkout. The script validates task counts, cumulative deadlines and outcome partitions. With authorized access to the private study archive, passing its path as an argument recalculates the rows from three ledgers. Public counts alone cannot authenticate the original runs or repeat the private grading. The prompts, patches, hidden tests and raw logs remain private.

### Check the numbers a reader sees

Changing a number in a sentence leaves the chart data untouched. To catch that kind of mistake, run `python3 claims.py` here in a trusted checkout with Node.js 20+ installed. No package install, model or private archive is needed.

[render.mjs](render.mjs) runs the portfolio’s study templates and slider handler in memory. [claims.py](claims.py) independently recalculates the figures from the public records and checks the text and chart labels in both languages at every whole second from 60 to 600. It also checks the answer and citation views and the corresponding comparisons in the profile and study READMEs.

The checks cover selected claims in the three studies below. The bold-markup count and cross-language sample size are fixed study details checked for consistency. The tests cannot reconstruct the private grading or check the visual layout. When rewording a checked passage, update its text match and keep the expected calculation tied to the records.

## Where did the 30 seconds go?

My two-minute cutoff made one example stand out. Was that delay unusual? I subtracted the final recheck time from the time the verified diff appeared, using all 53 attempts with both events. Seven never reached review. They stay in the deadline counts, with no time assigned to a missing display.

| Recheck to display | Patches | Min (s) | Median (s) | Max (s) |
|---|---:|---:|---:|---:|
| Mistral | 19 | 29.548 | 30.058 | 30.718 |
| DeepSeek | 20 | 29.077 | 30.072 | 31.077 |
| Qwen4 | 14 | 29.093 | 29.592 | 30.120 |
| **All displayed** | **53** | **29.077** | **30.069** | **31.077** |

A similar wait appears in every configuration. That gives me a place to look before I spend time changing models.

### The 17 patches still waiting for display at two minutes

The public data includes extra timestamps for the 17 attempts where **recheck ≤ 120 s < display**. Here is how their waits break down. Run `python3 deadlines.py` to recalculate both tables.

| Interval | Median per selected attempt |
|---|---:|
| Recheck to start of cleanup | 0.408 ms |
| Start of cleanup to second VM stop record | 29.137 s |
| Second VM stop record to display | 0.951 s |

Across these 17 attempts, the middle interval accounts for **496.272 of 512.430 seconds** of total waiting time (96.85%). I summed intervals before dividing. Adding the three medians would give a different quantity.

Two cautions matter. I selected waits that crossed the 120-second cutoff. The other 36 displayed attempts have a median wait of 29.602 seconds, but this dataset lacks their intermediate markers. Also, the cleanup interval includes multiple operations. A stop record alone cannot tell me which call took the time or how much I could save.

### What I would measure next

1. Record monotonic start and end times for state checks, the stop request, confirmation of shutdown, disk checks, diff validation and rendering. Keep the existing test and isolation rules.
2. Repeat tasks on the same hardware. Alternate the current and candidate versions within each task and configuration. Separate cold starts from warm runs.
3. Count every attempt, including timeouts and blocked changes. Report paired timing differences for completed pairs alongside the deadline counts. Treat any change to the original files, incomplete cleanup or missing verification as a failed safety check.

This is the follow-up design. No code change or speedup on the Mac is claimed here.

## 1 · When could a reviewer inspect a patch?

| Configuration | Within 120 s | Within 180 s | Within 300 s | Within 600 s | Fixed checks passed / judged |
|---|---:|---:|---:|---:|---:|
| Qwen4 | 10/20 | 14/20 | 14/20 | 14/20 | 17/17 |
| DeepSeek | 5/20 | 18/20 | 20/20 | 20/20 | 20/20 |
| Mistral | 16/20 | 19/20 | 19/20 | 19/20 | 20/20 |

The same 20 synthetic Python tasks ran through Codex CLI and PAI with Lima isolation, once each. Timing spans acceptance through model load, isolated tests, reapplication to a clean copy and a verified diff on a test panel. Each deadline counts cumulative deliveries. The experiment ended before user approval or saving.

### Where were the other patches at 120 seconds?

| Configuration | CLI response validated | Rechecked and still waiting for display | Ready to inspect |
|---|---:|---:|---:|
| Mistral | 20 | 2 | 16 |
| DeepSeek | 16 | 11 | 5 |
| Qwen4 | 20 | 4 | 10 |

The first column includes attempts that reached later stages. Of the 53 patches eventually displayed, 31 were visible at 120 seconds, 17 were waiting for display and five had yet to finish the recheck. On **10 of the 11** waiting DeepSeek runs, 120 seconds fell between the start of cleanup and the second VM stop record. The eleventh was task 01.

| DeepSeek · task 01 | Seconds since acceptance |
|---|---:|
| CLI response validated | 78.353 |
| Final test recheck complete | 89.884 |
| Second VM stop recorded | 119.504 |
| Verified diff on screen | **120.435** |

I chose this example after seeing the data. For this patch the second VM stop was already on record at two minutes. Across all 53 displayed patches the median wait from the earlier **validated CLI response** was 41.204 seconds. That includes the tests as well as the wait after the final recheck.

- **130 seconds, exploratory.** Nine more DeepSeek diffs appeared in ten seconds. The counts reached 17 for Mistral, 14 for DeepSeek and 12 for Qwen4. I added this cutoff after seeing the distribution.
- **180 seconds, paired by task.** Both Mistral and DeepSeek delivered on 17 tasks. Mistral alone delivered on two and DeepSeek alone on one. That gives 19 versus 18 with three disagreements.
- **300 to 600 seconds.** No additional diffs appeared. Every cutoff reuses the same attempts. A one-task lead on a small sample gives me little reason to switch configurations.

### What kept seven attempts out of review?

All 57 proposals with a functional verdict passed the four public checks and seven separately maintained checks. Four failed the submitted suite, which also included generated tests. Two more proposals had invalid formats. One lacked evidence of resource-limit enforcement. I kept that attempt on hold and revised the monitor. The missing record leaves actual resource use unresolved.

On task 03, all three proposals passed the fixed checks. Only DeepSeek cleared the submitted suite. Without the generated tests and complete diffs I can't attribute a failure to the implementation or the test. With no confirmed incorrect patch in the fixed checks, I can't estimate a false-acceptance rate.

All 60 attempts left the originals unchanged. I discarded the 53 review candidates. GLM stayed unloaded because its projected memory use exceeded my limit. The earlier four-model integration trial below used a different workload.

## 2 · Was the answer usable as delivered?

| Configuration | Content | Format | Both | Code | Empty | Text within 30 s |
|---|---:|---:|---:|---:|---:|---:|
| Qwen4 | 217/259 | 252/339 | 168/259 | 30/30 | 24/340 | 285/340 |
| DeepSeek | 206/259 | 286/339 | 203/259 | 30/30 | 33/340 | 267/340 |
| Mistral | 223/259 | 321/339 | 223/259 | 30/30 | 18/340 | 280/340 |

Each configuration saw the same 340 questions. The 1,020 attempts include 75 empty answers. Content covers GPQA Diamond, MMLU-Pro, AIME 2025, custom statistics and ML, and Japanese comprehension and translation. Format also covers IFEval and a HumanEval+ subset. One flawed custom item remains in timing only. Code success required all 32 fixed cases per item. Zero eligible items means the metric is inapplicable. Text means the first non-whitespace answer received by the harness. Missing answers stay in the 30-second denominator.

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
