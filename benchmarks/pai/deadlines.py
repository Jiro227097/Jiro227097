"""Local Python repair study. One attempt per task and configuration.

Run with Python 3.9+ and no dependencies. Use --test for regression checks
or --json for the compact portfolio extract. Use --page docs/index.html
to compare the observations and bilingual cleanup totals with this snapshot.
It cannot rerun inference or establish the correctness of an unseen patch.

Each clock starts when the harness accepts one task. "Answer" ends at CLI
response validation, before testing. "Verify" ends at the final recheck.
"Review" means the checked diff was ready on the test screen. All displayed
patches were discarded. No human approval or deployment was evaluated.
"""

import argparse
import json
import math
import re
import statistics
import unittest
from collections import Counter
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path
from typing import NamedTuple, Optional


MODELS = ("Mistral", "DeepSeek", "Qwen4")
TASKS = range(1, 21)
EXPECTED = {(m, task) for m in range(len(MODELS)) for task in TASKS}
# GLM was held before dispatch. It has no measurements in this study.
STOPS = {
    "suite": "submitted test suite failed despite passing fixed checks",
    "format": "invalid proposal format",
    "evidence": "insufficient evidence of enforced resource limits",
}


class Trial(NamedTuple):
    model: int
    task: int
    answer: float
    verify: Optional[float]
    review: Optional[float]
    status: str


# Task numbers align across configurations. All durations are in seconds.
TRIALS = (
    Trial(0,  1,  65.258405,  75.722347, 105.815154, "ready"),
    Trial(0,  2,  54.044933,  66.738799,  96.371447, "ready"),
    Trial(0,  3,  62.827957,       None,       None, "suite"),
    Trial(0,  4,  71.359241,  82.862936, 112.437189, "ready"),
    Trial(0,  5,  65.388832,  75.890111, 106.528108, "ready"),
    Trial(0,  6, 115.246155, 126.978521, 156.560892, "ready"),
    Trial(0,  7,  66.384956,  77.283553, 106.887544, "ready"),
    Trial(0,  8,  76.385370,  87.849014, 117.435850, "ready"),
    Trial(0,  9,  60.910432,  72.555311, 102.599939, "ready"),
    Trial(0, 10,  84.905089,  97.442678, 127.038180, "ready"),
    Trial(0, 11,  60.461461,  71.926244, 101.996438, "ready"),
    Trial(0, 12,  69.631979,  80.385860, 110.460414, "ready"),
    Trial(0, 13,  63.140459,  74.838040, 104.941213, "ready"),
    Trial(0, 14,  73.937290,  85.486598, 116.071618, "ready"),
    Trial(0, 15,  67.520997,  77.879006, 107.971649, "ready"),
    Trial(0, 16,  76.606970,  88.377591, 117.978392, "ready"),
    Trial(0, 17,  60.614273,  71.992670, 102.062068, "ready"),
    Trial(0, 18,  89.051075, 100.654295, 130.712128, "ready"),
    Trial(0, 19,  65.610631,  76.355737, 105.903991, "ready"),
    Trial(0, 20,  58.080331,  69.452972, 100.170600, "ready"),
    Trial(1,  1,  78.353370,  89.883919, 120.435263, "ready"),
    Trial(1,  2,  81.178155,  92.787074, 122.382644, "ready"),
    Trial(1,  3,  82.065645,  92.824036, 123.410942, "ready"),
    Trial(1,  4, 178.895715, 190.574457, 220.160548, "ready"),
    Trial(1,  5,  63.822153,  75.409709, 104.982244, "ready"),
    Trial(1,  6, 124.563320, 136.191460, 166.263600, "ready"),
    Trial(1,  7,  82.664115,  94.398030, 123.475359, "ready"),
    Trial(1,  8,  87.181991,  98.824214, 129.880087, "ready"),
    Trial(1,  9,  80.725325,  92.354066, 122.426776, "ready"),
    Trial(1, 10, 104.216719, 116.118917, 146.721035, "ready"),
    Trial(1, 11,  73.186285,  84.709383, 114.295337, "ready"),
    Trial(1, 12,  65.867059,  77.466454, 107.055169, "ready"),
    Trial(1, 13, 124.847549, 136.451035, 167.034801, "ready"),
    Trial(1, 14,  87.473211,  99.237684, 130.314819, "ready"),
    Trial(1, 15,  69.914345,  81.350643, 111.422176, "ready"),
    Trial(1, 16, 187.313011, 198.773864, 229.368711, "ready"),
    Trial(1, 17,  88.444648,  99.493437, 129.595494, "ready"),
    Trial(1, 18,  83.286670,  93.879842, 123.957331, "ready"),
    Trial(1, 19,  80.670001,  92.158598, 121.714813, "ready"),
    Trial(1, 20,  73.944975,  85.550667, 115.128358, "ready"),
    Trial(2,  1,  83.872533,  94.430089, 124.536334, "ready"),
    Trial(2,  2,  61.830816,  73.245393, 102.338119, "ready"),
    Trial(2,  3,  69.633056,       None,       None, "suite"),
    Trial(2,  4, 103.235304, 113.859469, 143.959013, "ready"),
    Trial(2,  5,  52.725254,  64.862940,  94.945224, "ready"),
    Trial(2,  6,  65.069535,  76.659644, 106.231039, "ready"),
    Trial(2,  7,  56.918878,       None,       None, "evidence"),
    Trial(2,  8,  96.421701, 108.227037, 138.322346, "ready"),
    Trial(2,  9,  63.280998,       None,       None, "suite"),
    Trial(2, 10,  62.806241,  74.249672, 103.821524, "ready"),
    Trial(2, 11,  54.273870,  65.536697,  95.076904, "ready"),
    Trial(2, 12,  60.560874,       None,       None, "suite"),
    Trial(2, 13,  82.796458,  93.420591, 123.540963, "ready"),
    Trial(2, 14,  61.250487,  71.829831, 101.910128, "ready"),
    Trial(2, 15,  54.830070,       None,       None, "format"),
    Trial(2, 16,  63.540506,  75.103357, 104.692544, "ready"),
    Trial(2, 17,  53.898855,  65.995492,  95.558932, "ready"),
    Trial(2, 18,  63.294262,  74.750275, 104.345322, "ready"),
    Trial(2, 19,  62.790381,       None,       None, "format"),
    Trial(2, 20,  52.264900,  65.347161,  94.890557, "ready"),
)

# Only trials between recheck and review at 120 s. Values are the start
# of cleanup and the second VM stop record, not individual API timings.
CLEANUP = {
    (0, 10): ( 97.443135, 126.083636),
    (0, 18): (100.654674, 129.780198),
    (1,  1): ( 89.884343, 119.504448),
    (1,  2): ( 92.787517, 121.427553),
    (1,  3): ( 92.824479, 122.460198),
    (1,  7): (   94.3984, 122.532382),
    (1,  8): ( 98.824604, 128.952549),
    (1,  9): ( 92.354483, 121.491096),
    (1, 10): (116.119321, 145.750229),
    (1, 14): ( 99.238075, 129.374589),
    (1, 17): ( 99.493845, 128.632592),
    (1, 18): ( 93.880223, 123.019795),
    (1, 19): ( 92.159039, 120.784937),
    (2,  1): ( 94.430472, 123.562324),
    (2,  4): (113.859858, 142.995171),
    (2,  8): (108.227506, 137.364626),
    (2, 13): ( 93.421013, 122.556227),
}


def seconds(x):
    return type(x) in (int, float) and math.isfinite(x) and x > 0


def waiting(t):
    return t.status == "ready" and t.verify <= 120 < t.review


def validate(rows, cleanup):
    seen = set()
    pending = {}
    for t in rows:
        key = t.model, t.task
        if type(t.model) is not int or type(t.task) is not int or key not in EXPECTED:
            raise ValueError("Unexpected configuration or task")
        if key in seen:
            raise ValueError(f"Duplicate trial {key}")
        seen.add(key)
        if not seconds(t.answer):
            raise ValueError(f"Invalid response time {key}")
        if t.status == "ready":
            if not seconds(t.verify) or not seconds(t.review):
                raise ValueError(f"Incomplete timing {key}")
            if not t.answer <= t.verify <= t.review:
                raise ValueError(f"Out-of-order timing {key}")
            if waiting(t):
                pending[key] = t
        elif t.status not in STOPS or t.verify is not None or t.review is not None:
            raise ValueError(f"Inconsistent stop record {key}")
    if seen != EXPECTED:
        raise ValueError("Missing trials")
    if set(cleanup) != set(pending):
        raise ValueError("Cleanup sample differs from the 120-second waiting set")
    for key, (start, end) in cleanup.items():
        t = pending[key]
        if not seconds(start) or not seconds(end) or not t.verify <= start <= end <= t.review:
            raise ValueError(f"Invalid event order {key}")


def by_deadline(rows, deadline, event="review"):
    """Keep the denominator fixed, even for tasks that never reached review."""
    groups = [set() for _ in MODELS]
    for t in rows:
        elapsed = getattr(t, event)
        if elapsed is not None and elapsed <= deadline:
            groups[t.model].add(t.task)
    return groups


def counts(rows, deadline, event="review"):
    return tuple(map(len, by_deadline(rows, deadline, event)))


def at_120(rows, cleanup):
    """Count display waits and their overlap with the cleanup window."""
    waits = [0] * len(MODELS)
    during = [0] * len(MODELS)
    for t in rows:
        if waiting(t):
            waits[t.model] += 1
            start, end = cleanup[t.model, t.task]
            during[t.model] += start <= 120 < end
    return tuple(waits), tuple(during)


def paired(rows, deadline):
    m, d, _ = by_deadline(rows, deadline)
    return len(m & d), len(m - d), len(d - m), len(set(TASKS) - m - d)


def elapsed(start, end):
    """Subtract the published decimal seconds before summarizing or rounding."""
    return Decimal(str(end)) - Decimal(str(start))


def distribution(durations):
    values = list(durations)
    return len(values), min(values), statistics.median(values), max(values)


def cleanup_intervals(rows, cleanup):
    """Split only the observed waits crossing 120 s. Never impute other windows."""
    for t in rows:
        if waiting(t):
            start, stop = cleanup[t.model, t.task]
            yield (elapsed(t.verify, start), elapsed(start, stop),
                   elapsed(stop, t.review))


def report_waits(rows, cleanup):
    # validate() established complete coverage, event order and sample membership.
    displayed = [t for t in rows if t.status == "ready"]

    def line(label, values):
        n, low, median, high = distribution(values)
        print(f"{label:<32} {n:>3} {low:>11.6f} {median:>11.6f} {high:>11.6f}")

    print("Final recheck to visible diff (seconds). Only displayed attempts have both times.")
    print(f"{'Configuration':<32} {'n':>3} {'min':>11} {'median':>11} {'max':>11}")
    for i, model in enumerate(MODELS):
        line(model, (elapsed(t.verify, t.review) for t in displayed if t.model == i))
    line("All displayed", (elapsed(t.verify, t.review) for t in displayed))

    selected = [t for t in displayed if waiting(t)]
    print("Selection rule: recheck <= 120 s < display. Only this subset has cleanup markers.")
    line("Other displayed attempts", (elapsed(t.verify, t.review) for t in displayed
                                      if not waiting(t)))
    line("Selected", (elapsed(t.verify, t.review) for t in selected))
    before, during, after = zip(*cleanup_intervals(displayed, cleanup))
    line("  Recheck to cleanup start", before)
    line("  Cleanup start to VM stop #2", during)
    line("  VM stop #2 to display", after)
    total = sum(elapsed(t.verify, t.review) for t in selected)
    window = sum(during)
    print(f"Cleanup window in selected waits: {window:.6f} s / {total:.6f} s = {100 * window / total:.2f}%")
    print("This ratio uses sums. Stage medians need not add up.")
    print("The window spans multiple operations. It cannot isolate shutdown cost or savings.")


def report():
    print(f"{len(TRIALS)} first attempts. Each column uses the same 20 tasks.")
    print("Seconds | CLI responses / reviewable diffs by deadline")
    print("        |", "  ".join(f"{name:>10}" for name in MODELS))
    for d in (60, 120, 130, 180, 300, 600):
        cols = zip(counts(TRIALS, d, "answer"), counts(TRIALS, d))
        print(f"{d:>7} |", "  ".join(f"{a:>5} / {r:>2}" for a, r in cols))
    print("130 s was added after inspection. All cutoffs use the same trials.")
    print("Rechecked, awaiting display at 120 s / subset in cleanup window:")
    for model, (n, k) in zip(MODELS, zip(*at_120(TRIALS, CLEANUP))):
        print(f"  {model}: {n} waiting, {k} in cleanup")
    print("180 s: both, Mistral only, DeepSeek only, neither:", paired(TRIALS, 180))
    gaps = [t.review - t.answer for t in TRIALS if t.status == "ready"]
    print(f"Response to review: median {statistics.median(gaps):.3f} s (n={len(gaps)})")
    report_waits(TRIALS, CLEANUP)
    stops = Counter(t.status for t in TRIALS if t.status != "ready")
    print(f"Did not reach review: {sum(stops.values())}")
    for key, reason in STOPS.items():
        print(f"  {reason}: {stops[key]}")
    print("These are configuration-level observations, not model accuracy.")


def snapshot():
    return json.dumps({"models": MODELS, "trials": TRIALS},
                      allow_nan=False, separators=(",", ":"))


class SnapshotParser(HTMLParser):
    """Read one snapshot and collect inline source without executing it."""

    def __init__(self):
        super().__init__()
        self.active = False
        self.data = None
        self.inline = []
        self.in_script = False

    def handle_starttag(self, tag, attrs):
        if tag == "script" and not attrs:
            self.inline.append([])
            self.in_script = True
        if ("id", "pai-deadlines") not in attrs:
            return
        fields = dict(attrs)
        if (tag != "script" or fields.get("type") != "application/json"
                or len(fields) != len(attrs) or "src" in fields or self.data is not None):
            raise ValueError("Invalid or duplicate pai-deadlines element")
        self.data = []
        self.active = True

    def handle_data(self, data):
        if self.active:
            self.data.append(data)
        if self.in_script:
            self.inline[-1].append(data)

    def handle_endtag(self, tag):
        if tag == "script":
            self.active = False
            self.in_script = False


def strict_json(text):
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("Duplicate JSON key")
        return obj

    def reject(token):
        raise ValueError(f"Invalid JSON constant: {token}")

    # Python considers True, 1 and 1.0 equal. Tag numbers and preserve decimals.
    return json.loads(text, object_pairs_hook=unique, parse_constant=reject,
                      parse_int=lambda n: ("int", int(n)),
                      parse_float=lambda n: ("float", Decimal(n)))


def check_snapshot(html):
    page = SnapshotParser()
    page.feed(html)
    page.close()
    if page.active or page.data is None:
        raise ValueError("Missing or incomplete pai-deadlines script")
    if strict_json("".join(page.data)) != strict_json(snapshot()):
        raise ValueError("Embedded deadlines differ from the published trials")
    return page


def cleanup_claims():
    """Use unrounded elapsed seconds. The denominator includes the entire wait."""
    selected = [t for t in TRIALS if waiting(t)]
    n = len(selected)
    total = sum(elapsed(t.verify, t.review) for t in selected)
    window = sum(part[1] for part in cleanup_intervals(TRIALS, CLEANUP))
    return {
        "ja": (f"2分時点で再検査済み・表示待ちの{n}件",
               f"この{n}件の待ち時間の合計{total:.2f}秒のうち{window:.2f}秒が、"
               "終了処理の開始から2回目の仮想マシン停止記録まで"),
        "en": (f"For {n} patches that had passed the recheck but were still waiting at two minutes",
               f"Of their combined {total:.2f} seconds of waiting, {window:.2f} fell between "
               "the start of cleanup and the second virtual machine stop record"),
    }


def check_cleanup_text(lang, text):
    first, second = cleanup_claims()[lang]
    if not text.startswith(first) or text.count(first) != 1 or text.count(second) != 1:
        raise ValueError(f"docs/index.html [cleanup {lang}] expected '{first} … {second}', got {text!r}")


def check_page(html):
    page = check_snapshot(html)
    # Check the two arguments independently, even when only Python is available.
    # claims.py also exercises the rendered text and slider in the checkout.
    pattern = re.compile(
        r"^function displayWaits\(\)\s*\{(.*?)^\}", re.M | re.S)
    blocks = [body for script in page.inline for body in pattern.findall("".join(script))]
    if len(blocks) != 1:
        raise ValueError("Expected one displayWaits function in docs/index.html")
    phrases = re.findall(
        r"^\s*const selected\s*=\s*l\(\s*'([^'\n]*)'\s*,\s*'([^'\n]*)'\s*\);\s*$",
        blocks[0], re.M)
    if len(phrases) != 1:
        raise ValueError("Expected one bilingual cleanup explanation in displayWaits")
    for lang, text in zip(("ja", "en"), phrases[0]):
        check_cleanup_text(lang, text)


class Checks(unittest.TestCase):
    def test_snapshot(self):
        tag = '<script type="application/json" id="pai-deadlines">'
        body = snapshot()
        valid = tag + body + "</script>"
        pretty = json.dumps(json.loads(body), indent=2)
        check_snapshot(tag + pretty + "</script>")
        check_snapshot('<script>/* ignored */</script>' + valid)
        for bad in ("", valid + valid, tag + body, tag + "</script>", "<!--" + valid + "-->",
                    valid.replace("application/json", "text/javascript"),
                    valid.replace('{"models"', '{"models":[],"models"'),
                    valid.replace('{"models"', '{"x":NaN,"models"'),
                    valid.replace('"trials":', '"trials"'),
                    valid.replace("[0,1,", "[0,true,", 1),
                    valid.replace("[0,1,", "[0,1.0,", 1),
                    valid.replace("65.258405", "65.258405000000001", 1),
                    valid.replace('"ready"', '"suite"', 1)):
            self.assertRaises(ValueError, check_snapshot, bad)

    def test_cleanup_copy(self):
        claims = cleanup_claims()
        ja, en = (" … ".join(claims[lang]) for lang in ("ja", "en"))
        prose = f"const selected=l('{ja}','{en}');"
        tag = '<script type="application/json" id="pai-deadlines">' + snapshot() + "</script>"

        def page(code):
            return tag + "<script>\nfunction displayWaits(){\n" + code + "\n}\n</script>"

        check_page(page(prose))
        for old, new in (("496.27秒", "996.27秒"), ("496.27 fell", "996.27 fell"),
                         ("512.43秒", "512.43分"), ("seconds of", "minutes of"),
                         ("この17件", "この16件"), ("For 17", "For 18"), ("2分時点", "12分時点"),
                         ("two minutes", "three minutes"), ("second virtual", "first virtual")):
            with self.subTest(old=old):
                self.assertIn(old, prose)
                self.assertRaises(ValueError, check_page, page(prose.replace(old, new)))
        for bad in ("", prose + "\n" + prose, prose.replace(ja, en),
                    prose.replace("512.43", "X").replace("496.27", "512.43").replace("X", "496.27")):
            self.assertRaises(ValueError, check_page, page(bad))

    def test_deadlines(self):
        validate(reversed(TRIALS), CLEANUP)
        for d, result in [(60, (0, 0, 0)), (120, (16, 5, 10)), (130, (17, 14, 12)),
                          (180, (19, 18, 14)), (300, (19, 20, 14)), (600, (19, 20, 14))]:
            self.assertEqual(counts(TRIALS, d), result)
        self.assertEqual(counts(TRIALS, 120, "answer"), (20, 16, 20))
        self.assertEqual(paired(TRIALS, 180), (17, 2, 1, 0))
        self.assertEqual(at_120(TRIALS, CLEANUP), ((2, 11, 4), (2, 10, 4)))
        self.assertEqual(Counter(t.status for t in TRIALS),
                         dict(ready=53, suite=4, format=2, evidence=1))

    def test_boundary(self):
        sample = [Trial(0, 1, 60, 90, 120, "ready"),
                  Trial(0, 2, 60, 90, 120.000001, "ready")]
        self.assertEqual(counts(sample, 120), (1, 0, 0))

    def test_display_waits(self):
        displayed = [t for t in TRIALS if t.status == "ready"]
        for model, n, low, middle, high in (
                (0, 19, "29.548254", "30.057833", "30.717628"),
                (1, 20, "29.077329", "30.072425", "31.077135"),
                (2, 14, "29.092726", "29.592117", "30.120372"),
                (None, 53, "29.077329", "30.069398", "31.077135")):
            gaps = (elapsed(t.verify, t.review) for t in displayed
                    if model is None or t.model == model)
            self.assertEqual(distribution(gaps), (n, Decimal(low), Decimal(middle), Decimal(high)))
        other = [elapsed(t.verify, t.review) for t in displayed if not waiting(t)]
        self.assertEqual((len(other), statistics.median(other)), (36, Decimal("29.602396")))

    def test_cleanup_partition(self):
        selected = [t for t in TRIALS if waiting(t)]
        parts = list(cleanup_intervals(TRIALS, CLEANUP))
        self.assertEqual(len(parts), 17)
        self.assertEqual([sum(row) for row in parts],
                         [elapsed(t.verify, t.review) for t in selected])
        self.assertEqual([statistics.median(col) for col in zip(*parts)],
                         [Decimal("0.000408"), Decimal("29.136613"), Decimal("0.950744")])
        self.assertEqual(sum(row[1] for row in parts), Decimal("496.271563"))
        self.assertEqual(sum(map(sum, parts)), Decimal("512.429551"))
        self.assertEqual(statistics.median(map(sum, parts)), Decimal("30.099544"))

    def test_cleanup_boundaries(self):
        sample = [Trial(0, 1, 60, 90, 120, "ready"),
                  Trial(0, 2, 60, 120, 121, "ready"),
                  Trial(0, 3, 60, 100, 120.000001, "ready"),
                  Trial(0, 4, 60, 120.000001, 130, "ready"),
                  Trial(0, 5, 60, None, None, "format")]
        windows = {(0, 2): (120, 121), (0, 3): (110, 120)}
        self.assertEqual(at_120(sample, windows), ((2, 0, 0), (1, 0, 0)))
        self.assertEqual(list(cleanup_intervals(sample, windows)),
                         [(0, 1, 0), (10, 10, Decimal("0.000001"))])
        extra = dict(CLEANUP)
        extra[0, 1] = (80, 90)
        self.assertRaises(ValueError, validate, TRIALS, extra)

    def test_bad_records(self):
        self.assertRaises(ValueError, validate, TRIALS[1:], CLEANUP)
        for change in (dict(task=2), dict(model=True), dict(answer=math.nan),
                       dict(review=None), dict(verify=2), dict(status="suite"),
                       dict(status="other"), dict(review=math.inf)):
            with self.subTest(change=change):
                bad = (TRIALS[0]._replace(**change),) + TRIALS[1:]
                self.assertRaises(ValueError, validate, bad, CLEANUP)
        self.assertRaises(ValueError, validate, TRIALS, {})
        bad_window = dict(CLEANUP)
        bad_window[1, 1] = (121, 100)
        self.assertRaises(ValueError, validate, TRIALS, bad_window)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--json", action="store_true")
    mode.add_argument("--test", action="store_true")
    mode.add_argument("--page", type=Path, help="check the portfolio HTML")
    args = parser.parse_args()
    validate(TRIALS, CLEANUP)
    if args.test:
        unittest.main(argv=[parser.prog])
    elif args.json:
        print(snapshot())
    elif args.page:
        try:
            check_page(args.page.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
        print("Portfolio matches the recorded trials and both cleanup explanations (ja/en).")
    else:
        report()
