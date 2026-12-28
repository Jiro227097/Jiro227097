"""Recount a redacted PAI snapshot offline. Python 3.9+, no dependencies.

python3 verify.py          # print the case, coverage and timing
python3 verify.py --json   # emit the same observations for the site
python3 verify.py --test   # exercise the checks, including corrupt inputs

These are development observations on synthetic tasks. This script checks
the published records. It cannot authenticate logs or repeat inference.
"""

import json
import math
import sys
import unittest
from itertools import product
from typing import NamedTuple


# One Codex CLI / Qwen4 proposal on an ID-ordering task.
class Proposal(NamedTuple):
    public: tuple[int, int]
    separate: tuple[int, int]
    review_ready: bool
    original_unchanged: bool


PATCH = Proposal((11, 11), (5, 6), False, True)


def check_patch(patch):
    if type(patch.review_ready) is not bool:
        raise ValueError("Unknown gate decision")
    for passed, total in (patch.public, patch.separate):
        if (type(passed) is not int or type(total) is not int
                or not 0 <= passed <= total or total == 0):
            raise ValueError("Invalid test count")
        if passed < total and patch.review_ready:
            raise ValueError("Failing proposal offered for review")
    if patch.original_unchanged is not True:
        raise ValueError("Original changed during review")


# Separate task: one returns aggregation, two routes, two local clients.
# PAI mediates structured output. MCP calls tools directly via stdio.
# "pass" means end-to-end verification, excluding owner approval and save.
# "hold" reached review but lacked strict confirmation. "args" stopped
# at argument validation before editing. Run 2 is a separate follow-up
# (revised build for both GLM runs), never a repair within run 1.
class Run(NamedTuple):
    route: str
    cli: str
    model: str
    attempt: int
    status: str
    edits: int
    elapsed_ms: int  # whole trial, not time to first token or to review


# Codex CLI and Claude Code. Models in order: Qwen4-35B-A3B, DeepSeek
# V4 Flash, Mistral 5 Nano Preview, GLM-5.3-Flash.
RUNS = [
    Run('PAI', 'Codex',  'Qwen4',    1, 'hold', 1,  95003),
    Run('PAI', 'Codex',  'Qwen4',    2, 'pass', 1,  96615),
    Run('PAI', 'Codex',  'DeepSeek', 1, 'pass', 1, 138815),
    Run('PAI', 'Codex',  'Mistral',  1, 'pass', 1, 132448),
    Run('PAI', 'Codex',  'GLM',      1, 'pass', 1, 114052),
    Run('PAI', 'Claude', 'Qwen4',    1, 'pass', 1, 107358),
    Run('PAI', 'Claude', 'DeepSeek', 1, 'pass', 1, 130285),
    Run('PAI', 'Claude', 'Mistral',  1, 'pass', 1, 112782),
    Run('PAI', 'Claude', 'GLM',      1, 'pass', 1, 112606),
    Run('MCP', 'Codex',  'Qwen4',    1, 'pass', 1, 103990),
    Run('MCP', 'Codex',  'DeepSeek', 1, 'pass', 1, 130310),
    Run('MCP', 'Codex',  'Mistral',  1, 'pass', 1, 114809),
    Run('MCP', 'Codex',  'GLM',      1, 'args', 0,  79865),
    Run('MCP', 'Codex',  'GLM',      2, 'args', 0,  63900),
    Run('MCP', 'Claude', 'Qwen4',    1, 'pass', 1, 108468),
    Run('MCP', 'Claude', 'DeepSeek', 1, 'pass', 1, 135452),
    Run('MCP', 'Claude', 'Mistral',  1, 'pass', 1, 114584),
    Run('MCP', 'Claude', 'GLM',      1, 'args', 0,  74335),
    Run('MCP', 'Claude', 'GLM',      2, 'args', 0,  63033),
]

ROUTES = ('PAI', 'MCP')
CLIENTS = ('Codex', 'Claude')
MODELS = ('Qwen4', 'DeepSeek', 'Mistral', 'GLM')
FIRST = set(product(ROUTES, CLIENTS, MODELS, [1]))
FOLLOW_UP = {('PAI', 'Codex', 'Qwen4', 2),
             ('MCP', 'Codex', 'GLM', 2), ('MCP', 'Claude', 'GLM', 2)}


def coverage(runs):
    """Count unique verified configurations on first attempt and across trials."""
    seen, first, ever = set(), set(), set()
    for run in runs:
        if type(run.attempt) is not int or type(run.edits) is not int:
            raise ValueError("Expected integer trial counts")
        if run[:4] in seen:
            raise ValueError(f"Duplicate attempt: {run[:4]}")
        seen.add(run[:4])
        if type(run.elapsed_ms) is not int or run.elapsed_ms <= 0:
            raise ValueError("Invalid elapsed time")
        if (run.status, run.edits) not in {('pass', 1), ('hold', 1), ('args', 0)}:
            raise ValueError("Inconsistent status and edited candidate count")
        if run.status == 'pass':
            ever.add(run[:3])
            if run.attempt == 1:
                first.add(run[:3])
    if seen != FIRST | FOLLOW_UP:
        raise ValueError("Missing or unexpected trial")
    return {r: tuple(sum(key[0] == r for key in s) for s in (first, ever))
            for r in ROUTES}


# A separate seven-turn chat: request to next model ready, seconds.
# Qwen4 -> DeepSeek -> Mistral -> GLM -> Mistral -> DeepSeek -> Qwen4.
# Excludes initial startup, text generation and screen rendering.
SWITCHES = [20.624383, 10.567330, 14.215650, 8.690290, 21.881204, 8.803133]


def duration(value):
    return type(value) in (int, float) and math.isfinite(value) and value > 0


def switch_stats(times):
    if len(times) != 6 or not all(map(duration, times)):
        raise ValueError("Expected six positive switch times")
    ordered = sorted(times)
    return ordered[(len(times) - 1) // 2], ordered[-1]  # nearest-rank p50, max


# Earlier two-model response study, independent of the CLI trials.
# First non-whitespace content received, not display time or correctness.
# Percentiles in seconds are reported aggregates over n - missing.
class Body(NamedTuple):
    model: str
    n: int
    within30: int
    missing: int
    p50: float
    p95: float


BODY = [
    Body('Qwen4',    340, 285, 24, 2.3691,  41.4749),
    Body('DeepSeek', 340, 267, 33, 4.4641, 102.6644),
]


def check_body(rows):
    rows = tuple(rows)
    if sorted(r.model for r in rows) != ['DeepSeek', 'Qwen4']:
        raise ValueError("Expected one row per historical model")
    for r in rows:
        if any(type(n) is not int or n < 0 for n in (r.n, r.within30, r.missing)):
            raise ValueError("Invalid response count")
        measured = r.n - r.missing
        if r.n != 340 or measured < 20 or r.within30 > measured:
            raise ValueError("Invalid denominator or missing count")
        if not duration(r.p50) or not duration(r.p95) or r.p50 > r.p95:
            raise ValueError("Invalid body percentiles")
        for pct, seconds in [(50, r.p50), (95, r.p95)]:
            rank = (pct * measured + 99) // 100
            if (rank <= r.within30) != (seconds <= 30):
                raise ValueError("Percentile conflicts with 30-second count")


def report(as_json=False):
    check_patch(PATCH)
    counts = coverage(RUNS)
    p50, maximum = switch_stats(SWITCHES)
    check_body(BODY)
    if as_json:
        print(json.dumps({
            'patch': PATCH._asdict(),
            'runs': [r._asdict() for r in RUNS],
            'switches': SWITCHES,
            'body': [r._asdict() for r in BODY],
        }, separators=(',', ':'), allow_nan=False))
        return
    print("ID order:", PATCH)
    n = len(CLIENTS) * len(MODELS)
    for route, (first, ever) in counts.items():
        print(f"{route}: first {first}/{n}, including follow-ups {ever}/{n}")
    print(f"Switch (n={len(SWITCHES)}): p50 {p50:.3f}s, max {maximum:.3f}s")
    for r in BODY:
        measured = r.n - r.missing
        print(f"{r.model}: body within 30s {r.within30}/{r.n}, "
              f"later {measured - r.within30}, missing {r.missing}, "
              f"p50 {r.p50}s and p95 {r.p95}s (n={measured})")


class Checks(unittest.TestCase):
    def test_switches(self):
        self.assertEqual(switch_stats(SWITCHES), (10.567330, 21.881204))
        self.assertRaises(ValueError, switch_stats, SWITCHES[1:])
        for bad in (0, -1, True, math.inf, math.nan):
            self.assertRaises(ValueError, switch_stats, [bad] + SWITCHES[1:])

    def test_body(self):
        check_body(BODY)
        self.assertRaises(ValueError, check_body, BODY[:1] * 2)
        q, d = BODY
        for change in (dict(n=341), dict(within30=317), dict(missing=-1),
                       dict(p50=61), dict(p95=29), dict(p50=math.nan),
                       dict(missing=321, within30=18)):
            with self.subTest(change=change):
                self.assertRaises(ValueError, check_body, [q._replace(**change), d])

    def test_gate(self):
        check_patch(PATCH)
        for bad in (PATCH._replace(review_ready=True), PATCH._replace(public=(12, 11)),
                    PATCH._replace(original_unchanged=False)):
            self.assertRaises(ValueError, check_patch, bad)

    def test_recount(self):
        self.assertEqual(coverage(reversed(RUNS)), {'PAI': (7, 8), 'MCP': (6, 6)})

    def test_inconsistent_trials(self):
        for bad in (RUNS[1:], RUNS[:-1], RUNS[:-1] + [RUNS[0]],
                    RUNS[:-1] + [RUNS[-1]._replace(edits=1)],
                    RUNS[:-1] + [RUNS[-1]._replace(elapsed_ms=-1)]):
            self.assertRaises(ValueError, coverage, bad)


if __name__ == '__main__':
    if sys.argv[1:] == ['--test']:
        unittest.main(argv=sys.argv[:1])
    elif sys.argv[1:] == ['--json']:
        report(as_json=True)
    elif len(sys.argv) == 1:
        report()
    else:
        sys.exit('Usage: python3 verify.py [--test | --json]')
