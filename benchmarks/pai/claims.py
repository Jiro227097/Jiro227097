"""Run from a trusted checkout with Python 3.9+ and Node 20+.

Python calculates expectations from the public records. The renderer exercises
the site's own templates and slider handler, without a browser or inference.
"""
import json
import math
import re
import subprocess
import sys
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from statistics import median

import deadlines as d
import results


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WORDS = "zero one two three four five six seven eight nine ten eleven twelve".split()
ARMS = ("M3.BR.dense", "Q06.QR.dense", "M3.off.dense", "E5.off.stock", "M3.QR.dense", "E5.off.hybrid")
# These two details are reported in the study notes, not derivable from the
# public aggregate rows. Pin them for copy consistency only.
BOLD_ONLY = 36
CROSS_LANGUAGE = 23


def word(value):
    return WORDS[value] if 0 <= value < len(WORDS) else str(value)


def require(where, text, *claims):
    for claim in claims:
        # Don't accept 20/20 as a substring of 120/200.
        left = r"(?<![\d.,+−-])" if claim[0].isdigit() else ""
        right = r"(?!\d|[.,]\d)" if claim[-1].isdigit() else ""
        if text.count(claim) != 1 or not re.search(left + re.escape(claim) + right, text):
            raise ValueError(f"{where}: expected once {claim!r}, got {text!r}")


class Text(HTMLParser):
    """Read text nodes, ignoring comments and markup such as chart coordinates."""

    def __init__(self, html):
        super().__init__()
        self.parts = []
        self.feed(html)
        self.close()
        self.text = " ".join(" ".join(self.parts).split())

    def handle_data(self, data):
        self.parts.append(data)


def numbers(where, text, *expected):
    # Match the complete sequence within one claim, keeping decimal precision.
    # Ignore digits inside model names (Qwen4, M3). Include English number words.
    text = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", text)
    tokens = re.findall(r"(?<![A-Za-z0-9])[+−-]?\d+(?:\.\d+)?|\b(?:" +
                        "|".join(WORDS) + r")\b", text.lower(), flags=re.ASCII)
    actual = [str(WORDS.index(t)) if t in WORDS else t for t in tokens]
    if actual != list(map(str, expected)):
        raise ValueError(f"{where}: expected {expected}, got {actual} in {text!r}")


def check_cutoff(lang, s, note, chart):
    ja = lang == "ja"
    where = f"docs/index.html [{lang} {s}s]"
    rows = d.TRIALS
    shown = d.counts(rows, s)
    checked = d.counts(rows, s, "verify")
    both, first, second, _ = d.paired(rows, s)
    for model, n, v in zip(d.MODELS, shown, checked):
        waiting = f"{v-n}件 表示待ち" if ja else f"{v-n} waiting"
        require(where, chart, f"{model} {waiting} {n} / {len(d.TASKS)}")
    require(where, chart,
            f"両方が間に合った課題は{both}問。Mistralのみ{first}問、DeepSeekのみ{second}問。" if ja else
            f"Same {len(d.TASKS)} tasks · Both {both} · Mistral only {first} · DeepSeek only {second}")
    if s == 60:
        responses = sum(d.counts(rows, s, "answer"))
        expected = (1, responses) if ja else (responses, 1)
        require(where, note, "1分以内" if ja else "one minute")
        if sum(shown):
            raise ValueError(f"{where}: a patch was already available")
    elif s == 120:
        waits, during = d.at_120(rows, d.CLEANUP)
        expected = (shown[1], waits[1], during[1], 130-s)
        require(where, note, "DeepSeek", "10秒" if ja else "ten seconds")
    elif s == 130:
        extra = shown[1] - d.counts(rows, 120)[1]
        expected = (s-120, extra, s) if ja else (extra, s-120, s)
        require(where, note, "DeepSeek", "130秒" if ja else "130 seconds",
                "10秒" if ja else "ten seconds")
    elif s == 180:
        m, deep, _ = d.counts(rows, 120)
        gains = (shown[1]-deep, shown[0]-m, m-deep, shown[0]-shown[1])
        expected = (2, 1, *gains) if ja else gains
        require(where, note, "1分間" if ja else "extra minute",
                f"DeepSeekは{gains[0]}件、Mistralは{gains[1]}件" if ja else
                f"DeepSeek added {gains[0]} patches and Mistral added {word(gains[1])}")
    elif s >= 300:
        if shown != d.counts(rows, 300) or shown != d.counts(rows, 600):
            raise ValueError(f"{where}: the reported plateau no longer holds")
        stops = Counter(t.status for t in rows)
        expected = (5, 10, stops["suite"], stops["format"], stops["evidence"])
        require(where, note, "5分から10分" if ja else "five to ten minutes")
    else:
        expected = (len(rows), sum(shown), 1) if ja else (sum(shown), len(rows), 1)
        require(where, note, "1秒単位" if ja else "one second")
    numbers(where, note, *expected)


def check_repairs(page, data, body, detail, intro, take):
    lang = page["lang"]
    ja = lang == "ja"
    where = f"docs/index.html [{lang} repairs]"
    tasks, models = len(d.TASKS), len(d.MODELS)
    numbers(where, intro, *((tasks, models, 1) if ja else (models, tasks, 1)))
    require(where, body, "120秒 1分 2分 130秒 3分 5分 10分" if ja else
            "120 s 1 min 2 min 130 s 3 min 5 min 10 min")
    rows = d.TRIALS
    ready = [t for t in rows if t.status == "ready"]
    n, low, mid, high = d.distribution(d.elapsed(t.verify, t.review) for t in ready)
    left, right = (math.floor(2*low)-1)/2, math.ceil(2*high)/2
    require(where, body, f"{left:g} {(left+right)/2:g} {right:g}")
    if ja:
        require(where, body, "1件あたりの締切", "縦線は1件")
        require(where, body, f"{n}件すべてで、再検査から表示までが{low:.3f}〜{high:.3f}秒",
                f"中央値は{mid:.3f}秒", f"表示されなかった{len(rows)-n}件",
                f"約{mid:.0f}秒", f"{n}/{len(rows)}件がレビュー可能")
    else:
        require(where, body, f"Across all {n} displayed patches",
                f"from {low:.3f} to {high:.3f} seconds", f"median was {mid:.3f} seconds",
                f"The {word(len(rows)-n)} attempts without", f"{n} of {len(rows)} reached review")
    for i, name in enumerate(d.MODELS):
        gaps = [d.elapsed(t.verify, t.review) for t in ready if t.model == i]
        require(where, body, f"{name} ({len(gaps)}) {median(gaps):.3f}" + ("秒" if ja else " s"))
    require(where, body, *d.cleanup_claims()[lang])
    t = next(t for t in ready if (t.model, t.task) == (1, 1))
    late = 1000*d.elapsed(120, t.review)
    require(where, body, f"DeepSeek · 課題{t.task} · 2分の締切に{late:.0f}ミリ秒遅れ" if ja else
            f"DeepSeek · Task {t.task} · {late:.0f} ms past two minutes")
    labels = ("応答確認", "再検査完了", "差分表示") if ja else ("Response", "Recheck", "Review")
    for label, stamp in zip(labels, (t.answer, t.verify, t.review)):
        require(where, body, f"{label} {stamp:.3f} s")
    totals = list(map(sum, zip(*(results.totals(data["repairs"], m) for m in d.MODELS))))
    if ja:
        require(where, body, f"原本は{totals[-1]}/{len(rows)}件で不変")
    numbers(where, detail, t.task, totals[1], totals[8], *([models] if ja else []))
    check_cutoff(lang, page["index"], take, body)
    if [s for s, _, _ in page["slider"]] != list(range(60, 601)):
        raise ValueError(f"{where}: incomplete slider sweep")
    for s, note, chart in page["slider"]:
        check_cutoff(lang, s, note, Text(chart).text)


def check_answers(page, data, body, detail, intro, take):
    ja = page["lang"] == "ja"
    score = page["index"]
    where = f"docs/index.html [{page['lang']} answers {score}]"
    table = data["answers"]
    totals = [results.totals(table, name) for name in d.MODELS]
    m, deep, q = totals
    attempts = sum(x[0] for x in totals)
    blanks = sum(x[8] for x in totals)
    numbers(where, intro, m[0], *([] if ja else [len(totals)]), attempts, blanks)
    num, den = [(2, 1), (5, 1), (4, 3), (9, 0)][score]
    for name, row in zip(d.MODELS, totals):
        require(where, body, f"{name} {row[num]} / {row[den]}")
    expected = [(m[2]-q[2], q[1]), (m[5]-q[5], q[2]-q[5], BOLD_ONLY),
                (m[3],), (m[8], deep[8], q[8])]
    numbers(where, take, *expected[score])
    if score == 3:
        for name, row in zip(d.MODELS, totals):
            require(where, take, f"{name} {row[8]}件" if ja else f"{row[8]} for {name}")
    require(where, body, "30秒以内に本文" if ja else "Text by 30 s")
    code, instruction = table["Mistral", "code"][0], table["Mistral", "ifeval"][0]
    if ja:
        require(where, detail, f"内容{m[1]}問", f"コード{code}問とIFEval {instruction}問",
                f"不備{m[0]-m[3]}問", f"以前の{attempts-m[0]}応答", f"の{m[0]}応答を追加")
    else:
        require(where, detail, f"{code} code items and {instruction} IFEval items",
                f"{m[1]} content questions", f"{word(m[0]-m[3]).title()} flawed item",
                f"added {m[0]} Mistral", f"{attempts-m[0]} earlier observations")


def check_retrieval(page, data, body, detail, intro, take):
    arm = ARMS[page["index"]]
    where = f"docs/index.html [{page['lang']} {arm}]"
    pos, neg, top, ok, wrong, missed, refused, false, shown, cross, *_ = data["retrieval"][arm,]
    numbers(where, intro, pos+neg, pos, neg)
    fractions = re.findall(r"(?<![\d.,+−-])(\d+) / (\d+)(?!\d|[.,]\d)", body)
    expected = [(str(n), str(pos)) for n in (top, ok, wrong, missed)] + [(str(refused), str(neg))]
    if fractions != expected:
        raise ValueError(f"{where}: expected {expected}, got {fractions}")
    numbers(where, take, shown, wrong+false, wrong, false)
    require(where, body, "上位3件" if page["lang"] == "ja" else "top three")
    require(where, detail, f"{CROSS_LANGUAGE}問での正解は{cross}件" if page["lang"] == "ja" else
            f"{cross} of {CROSS_LANGUAGE} cross-language items")


def check_views(pages, data):
    checks = [check_repairs, check_answers, check_retrieval]
    expected = {(lang, view, index) for lang in ("ja", "en")
                for view, indices in enumerate(([120], range(4), range(len(ARMS)))) for index in indices}
    for page in pages:
        key = page["lang"], page["view"], page["index"]
        if key not in expected:
            raise ValueError(f"Unexpected or repeated view {key}")
        expected.remove(key)

        def paragraph(name):
            matches = re.findall(fr'<p class="{name}"[^>]*>(.*?)</p>', page["body"], re.S)
            if len(matches) != 1:
                raise ValueError(f"{key}: expected a single {name} paragraph")
            return Text(matches[0]).text

        checks[page["view"]](page, data, Text(page["body"]).text, Text(page["detail"]).text,
                             paragraph("studyIntro"), paragraph("studyTake"))
    if expected:
        raise ValueError(f"Missing views: {sorted(expected)}")


def test_extra_digits(pages):
    """Append a digit to one count at a time, after checking the clean output."""
    tested = 0
    for page in pages:
        for s, note, html in page.get("slider", []):
            if s not in (60, 120, 130, 150, 180, 300, 600):
                continue
            parts = [note, Text(html).text]
            for i, text in enumerate(parts):
                for token in re.finditer(r"(?<![A-Za-z0-9])\d+", text):
                    bad = parts.copy()
                    end = token.end()
                    bad[i] = text[:end] + "0" + text[end:]
                    try:
                        check_cutoff(page["lang"], s, *bad)
                    except ValueError:
                        tested += 1
                    else:
                        raise ValueError(f"Undetected extra digit at {s}s: {bad[i]!r}")
    if not tested:
        raise ValueError("No numeric mutation tests ran")
    print(f"Rejected {tested} extra-digit edits to the displayed deadline counts.")


def check_readmes(root, data):
    """Check the published comparisons against the public timings and aggregate rows."""

    def reader(path):
        text = (root / path).read_text(encoding="utf-8")
        text = re.sub(r"<!--.*?-->", "", text, flags=re.S).replace("**", "")
        blocks = [" ".join(b.split()) for b in re.split(r"\n\s*\n", text)]

        def check(anchor, *claims):
            blocks_found = [b for b in blocks if anchor in b]
            if len(blocks_found) != 1:
                raise ValueError(f"{path}: expected one block containing {anchor!r}, got {len(blocks_found)}")
            require(f"{path} [{anchor}]", blocks_found[0], *claims)
        return check

    profile = reader("README.md")
    study = reader("benchmarks/pai/README.md")
    rows, cleanup = d.TRIALS, d.CLEANUP
    tasks = len(d.TASKS)
    ready = [t for t in rows if t.status == "ready"]
    waits, during = d.at_120(rows, cleanup)
    selected = sum(waits)
    event = next(t for t in ready if (t.model, t.task) == (1, 1))
    stop = cleanup[1, 1][1]
    profile("Move the deadline", f"Recount {len(rows)} attempts")
    aggregates = sum(map(len, data.values()))
    study("Change the deadline", f"{len(rows)} timings", f"{aggregates} aggregate rows")
    study("aggregate rows are embedded", f"All {aggregates} aggregate rows")
    study("The separate cleanup intervals", f"the {selected} cases waiting for display at 120 seconds")
    study("slider handler in memory", "every whole second from 60 to 600")
    study("patches still waiting", f"The {selected} patches still waiting for display at two minutes")
    profile("One DeepSeek patch", f"final recheck at {event.verify:.3f} seconds",
            f"verified change at {event.review:.3f} seconds", "two-minute cutoff")
    profile("Each setup had", f"one attempt at the same {tasks} synthetic Python tasks")
    profile("I discarded the", f"discarded the {len(ready)} changes", f"All {len(rows)} attempts")
    study("A DeepSeek patch missed", f"cutoff by {1000*d.elapsed(120, event.review):.0f} ms",
          "two-minute cutoff", f"over {int(d.elapsed(event.verify, event.review))} seconds earlier",
          f"same {len(rows)} attempts")
    study("Timing spans acceptance", f"The same {tasks} synthetic Python tasks")
    study("DeepSeek · task 01", f"| CLI response validated | {event.answer:.3f} |",
          f"| Final test recheck complete | {event.verify:.3f} |",
          f"| Second VM stop recorded | {stop:.3f} |", f"| Verified diff on screen | {event.review:.3f} |")

    def distribution(group):
        return d.distribution(d.elapsed(t.verify, t.review) for t in group)

    n, lo, mid, hi = distribution(ready)
    study("Where did the", f"Where did the {mid:.0f} seconds go?")
    profile("wait after the recheck", f"all {n} patches", f"was {lo:.2f} to {hi:.2f} seconds")
    study("My two-minute cutoff", f"all {n} attempts with both events",
          f"{word(len(rows)-n).title()} never reached review")
    for i, name in enumerate((*d.MODELS, "All displayed")):
        size, low, mid, high = distribution(t for t in ready if i == len(d.MODELS) or t.model == i)
        study("| Recheck to display |", f"| {name} | {size} | {low:.3f} | {mid:.3f} | {high:.3f} |")
    before, middle, after = zip(*d.cleanup_intervals(rows, cleanup))
    total = sum(before) + sum(middle) + sum(after)
    study("| Interval |", f"| Recheck to start of cleanup | {1000*median(before):.3f} ms |",
          f"| Start of cleanup to second VM stop record | {median(middle):.3f} s |",
          f"| Second VM stop record to display | {median(after):.3f} s |")
    study("the middle interval accounts", f"Across these {selected} attempts",
          f"{sum(middle):.3f} of {total:.3f} seconds", f"({100*sum(middle)/total:.2f}%)")
    other, _, delay, _ = distribution(t for t in ready if not d.waiting(t))
    study("Two cautions matter", "120-second cutoff",
          f"other {other} displayed attempts have a median wait of {delay:.3f} seconds")
    cli = median(d.elapsed(t.answer, t.review) for t in ready)
    study("I chose this example", f"all {n} displayed patches", f"validated CLI response was {cli:.3f} seconds")

    counts = {s: d.counts(rows, s) for s in (120, 130, 180, 300, 600)}
    for s in (120, 180, 300):
        values = " | ".join(f"{v}/{tasks}" for v in counts[s])
        profile("| Ready within |", "| Ready within | Mistral | DeepSeek | Qwen4 |", f"| {s//60} minutes | {values} |")
    both, m_only, d_only, _ = d.paired(rows, 180)
    profile("At two minutes, another", f"another {waits[1]} DeepSeek patches",
            f"down to {word(m_only-d_only)}.", f"on {both} of the same tasks")
    shown = sum(counts[120])
    study("Where were the other patches", "at 120 seconds?")
    study("The first column includes", f"Of the {n} patches eventually displayed, {shown} were visible at 120 seconds",
          f"{selected} were waiting for display and {word(n-shown-selected)} had yet",
          f"On {during[1]} of the {waits[1]} waiting DeepSeek runs, 120 seconds fell between",
          f"The eleventh was task {event.task:02d}.")
    if not (event.verify <= stop < 120 < event.review and waits[1]-during[1] == 1):
        raise ValueError("Task 01 should be the only waiting DeepSeek case past the second stop")
    m130, d130, q130 = counts[130]
    study("seconds, exploratory", f"130 seconds, exploratory. {word(d130-counts[120][1]).title()} more DeepSeek",
          f"{m130} for Mistral, {d130} for DeepSeek and {q130} for Qwen4.")
    study("seconds, paired by task", f"180 seconds, paired by task. Both Mistral and DeepSeek delivered on {both} tasks",
          f"Mistral alone delivered on {word(m_only)} and DeepSeek alone on {word(d_only)}.",
          f"{both+m_only} versus {both+d_only} with {word(m_only+d_only)} disagreements")
    study("No additional diffs", "300 to 600 seconds. No additional diffs appeared")
    stops = Counter(t.status for t in rows)
    study("proposals with a functional verdict", f"All {n + stops['suite']} proposals",
          f"{word(stops['suite']).title()} failed the submitted suite",
          f"{word(stops['format']).title()} more proposals had invalid formats",
          f"{word(stops['evidence']).title()} lacked evidence")
    study("GLM stayed unloaded", f"All {len(rows)} attempts", f"discarded the {n} review candidates")
    failed = {t.task for t in rows if t.status == "suite"}
    shared = [k for k in failed if all(t.status == ("ready" if t.model == 1 else "suite")
                                      for t in rows if t.task == k)]
    if len(shared) != 1:
        raise ValueError("Expected one task where only DeepSeek cleared the submitted suite")
    study("Only DeepSeek cleared", f"On task {shared[0]:02d}, all {word(len(d.MODELS))} proposals")
    study("public data includes extra timestamps",
          f"{selected} attempts where recheck ≤ 120 s < display")
    answers = {}
    validated = d.counts(rows, 120, "answer")
    for i, name in enumerate(d.MODELS):
        repair = results.totals(data["repairs"], name)
        _, passed, unjudged, *_ = repair
        if repair[3:8] != [d.counts(rows, s)[i] for s in results.CUTS]:
            raise ValueError(f"{name}: aggregate counts differ from the per-task records")
        scores = " | ".join(f"{counts[s][i]}/{tasks}" for s in (120, 180, 300, 600))
        study("| Within 120 s | Within 180 s | Within 300 s | Within 600 s |", f"| {name} | {scores} | {passed}/{tasks-unjudged} |")
        study("| CLI response validated | Rechecked", f"| {name} | {validated[i]} | {waits[i]} | {counts[120][i]} |")
        answers[name] = results.totals(data["answers"], name)
        a, cn, c, fn, f, b, en, e, empty, early = answers[name]
        study("| Content | Format |", "Text within 30 s |",
              f"| {name} | {c}/{cn} | {f}/{fn} | {b}/{cn} | {e}/{en} | {empty}/{a} | {early}/{a} |")
    m, q = answers["Mistral"], answers["Qwen4"]
    attempts = sum(a[0] for a in answers.values())
    blanks = sum(a[8] for a in answers.values())
    profile("local trials, including", f"{attempts:,} local trials, including {blanks} empty answers",
            f"On {q[1]} shared questions, Mistral led Qwen4 by {word(m[2]-q[2])} correct answers ({m[2]} vs. {q[2]})",
            f"gap to {m[5]-q[5]} ({m[5]} vs. {q[5]})")
    study("Each configuration saw", f"same {q[0]} questions. The {attempts:,} attempts include {blanks} empty answers",
          "30-second denominator")
    study("contributed", f"contributed {attempts-m[0]} earlier responses",
          f"Mistral 5 Nano Preview added {m[0]}.")
    study("Qwen4 had", f"had {word(m[2]-q[2])} fewer correct answers than Mistral, yet {m[5]-q[5]} fewer",
          f"Of its {q[2]-q[5]} correct answers", f"{BOLD_ONLY} failed only because of bold markup")

    arms = data["retrieval"]
    for (key,), r in arms.items():
        encoder, reranker, view = key.split(".")
        label = encoder if reranker == "off" else f"{encoder} + {reranker}"
        view = "original" if view == "stock" else view
        study("| Target in top 3 |", f"| {label} · {view} | {r[2]}/{r[0]} | {r[3]}/{r[0]} | {r[6]}/{r[1]} | {r[4]+r[7]}/{r[8]} |")
    pos, neg, top, ok, wrong, missed, _, unsupported, shown, cross, *_ = arms["M3.BR.dense",]
    stock = arms["E5.off.stock",]
    study("encoders and three reranking choices", f"Each saw {pos} answerable questions",
          f"{CROSS_LANGUAGE} across English and Japanese, {pos-CROSS_LANGUAGE} within Japanese",
          f"and {neg} unsupported ones")
    study("On cross-language questions", f"from {stock[9]}/{CROSS_LANGUAGE} on the original path to {cross}/{CROSS_LANGUAGE} with M3 + BR")
    profile("fresh retrieval questions", f"{pos+neg} fresh retrieval questions",
            f"top three on {top}/{pos} answerable questions", f"supported the answer on {ok}/{pos}.",
            f"citation on {word(unsupported)} of the {neg} questions")
    study("BGE-M3 with the BGE reranker", f"top three {top}/{pos} times",
          f"right evidence {ok} times, gave {wrong} incorrect citations and abstained {missed} times",
          f"gave {unsupported} citations on unsupported questions", f"{wrong+unsupported} wrong out of {shown} citations",
          f"stock path also had {stock[4]+stock[7]} wrong, out of {stock[8]} shown")


def main():
    d.validate(d.TRIALS, d.CLEANUP)
    d.check_page((ROOT / "docs/index.html").read_text(encoding="utf-8"))
    data = results.read_public()
    results.check(data)
    check_readmes(ROOT, data)
    print("Profile and study README claims agree with the public records.")
    raw = subprocess.check_output(["node", str(HERE / "render.mjs")], timeout=30)
    pages = json.loads(raw)
    check_views(pages, data)
    sliders = sum(len(page.get("slider", [])) for page in pages)
    print(f"Checked {len(pages)} PAI views and {sliders} slider positions across ja/en.")
    test_extra_digits(pages)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(f"PAI claim check failed: {exc}")
