"""Repeat the next-week Markov comparison on fresh synthetic panels.

Design fixed before running seeds 3101..3120. The earlier exploration on
2027..2046 motivated a simple rule. Use two weeks of history only where the
latest week has no contact (N). Otherwise back off to one. There is no fitted
gate or threshold search. In the visit → webinar subset (VW), equality of
this rule and the first-order model follows by construction.

Reuse the ledger, state definitions and four-week close in sequence.py.
Independently count triples, fit and score. W3..109 targets train the models.
W114..152 targets test them on finalized records. This is retrospective, with
the same simulator and overlapping facilities across weeks. It does not test
online prediction, causal impact, or performance on another population.

Average losses within seed, then weight the 20 seeds equally. Positive paired
gain means lower loss for the named alternative. Quartiles describe simulation
variation (Q1, median, Q3). The Brier score sums squared errors
over all five next-week states (range 0..2), unlike the 13-week binary score.
Also check calibration in the large for a first order next week. The signed
gap is mean predicted probability minus the event rate, within each seed.
The spread across seeds is not a confidence interval. Counts are transitions.
Run python commercial/replication.py --check from the repository root.
"""
import argparse
import json

import numpy as np

if __package__:
    from . import generate, sequence
else:
    import generate
    import sequence


SEEDS = tuple(range(3101, 3121))
MODELS = ("one", "two", "switch")
CONTRASTS = ((0, 1), (0, 2), (1, 2))
N, V, W, F, O = range(5)


def _count(panel, start):
    # A triple ending at W3 starts at column 0. No forecasts after first order.
    windows = np.lib.stride_tricks.sliding_window_view(panel[:, start-3:], 3, axis=1)
    a, b, y = windows[windows[:, :, 1] != O].T
    if not len(y) or (a == O).any():
        raise ValueError("Invalid history or empty risk set")
    return np.bincount((a*4 + b)*5 + y, minlength=80).reshape(4, 4, 5)


def _fit(count):
    base = count.sum(axis=0) + 0.5
    one = np.broadcast_to(base / base.sum(axis=1, keepdims=True), count.shape)
    two = (count + 10*one) / (count.sum(axis=2, keepdims=True) + 10)
    switch = one.copy()
    switch[:, N] = two[:, N]
    models = np.stack([one, two, switch])
    np.testing.assert_allclose(models.sum(axis=-1), 1., atol=1e-14, rtol=0)
    return models


def _scores(count, p):
    # Aggregate per (previous, current, next) cell. Do not average sparse
    # histories equally. Brier(p, y) = 1 - 2 p[y] + sum_k p[k]^2.
    if count.sum() == 0:
        raise ValueError("Empty test cohort")
    weights = count / count.sum()
    brier = 1 - 2*p + (p*p).sum(axis=-1, keepdims=True)
    log = (-np.log(p)*weights).sum(axis=(1, 2, 3))
    squared = (brier*weights).sum(axis=(1, 2, 3))
    gap = (p[..., O]*weights.sum(axis=-1)).sum(axis=(1, 2)) - weights[..., O].sum()
    return np.stack([log, squared, gap])


def replay(seed):
    raw = generate.generate(seed)
    del raw["truth"]
    train = sequence._panel(raw, 109)
    test = sequence._panel(raw, 152)
    np.testing.assert_array_equal(train, test[:, :109])
    counts = _count(train, 3)
    p = _fit(counts)
    check, _, one, two = sequence._fit(train)
    np.testing.assert_array_equal(counts, check)
    np.testing.assert_allclose(p[0, 0], one[:O], rtol=0, atol=1e-14)
    np.testing.assert_allclose(p[1], two, rtol=0, atol=1e-14)

    holdout = _count(test, 114)
    vw = np.zeros_like(holdout)
    vw[V, W] = holdout[V, W]
    scores = {key: (int(c.sum()), _scores(c, p))
              for key, c in (("all", holdout), ("VW", vw))}
    # Verify aggregate scoring independently against the per-event ledger.
    a, b, y = sequence._events(test, 114)
    for key, ix in (("all", np.ones(len(y), dtype=bool)), ("VW", (a == V) & (b == W))):
        n, result = scores[key]
        if n != ix.sum():
            raise AssertionError("Wrong transition denominator")
        prob = p[:, a[ix], b[ix]]
        target = np.eye(5)[y[ix]]
        ref = [-(np.log(prob)*target).sum(axis=-1).mean(axis=1),
               ((prob-target)**2).sum(axis=-1).mean(axis=1),
               (prob[..., O]-target[:, O]).mean(axis=1)]
        np.testing.assert_allclose(result, ref, atol=1e-12, rtol=0)
    np.testing.assert_array_equal(scores["VW"][1][:, 0], scores["VW"][1][:, 2])
    return scores


def _round(x):
    return np.asarray(x).round(8).tolist()


def summarize(rows):
    n, scores = zip(*rows)
    log, brier, gaps = np.stack(scores, axis=1)
    result = dict(n=sum(n), range=[min(n), max(n)])
    for name, values in (("log", log), ("brier", brier)):
        block = {"means": _round(values.mean(axis=0))}
        for i, j in CONTRASTS:
            gain = values[:, i]-values[:, j]
            # Ties at numerical precision do not count as wins.
            block[MODELS[j]+"_vs_"+MODELS[i]] = dict(
                mean=_round(gain.mean()), q=_round(np.quantile(gain, [.25, .5, .75])),
                wins=int((gain > 1e-12).sum()), ties=int((abs(gain) <= 1e-12).sum()))
        result[name] = block
    result["orderGap"] = dict(mean=_round(gaps.mean(axis=0)),
                              meanAbsolute=_round(np.abs(gaps).mean(axis=0)))
    return result


def evaluate():
    if (sequence.STATES, sequence.TRAIN, sequence.START, sequence.END, sequence.LAG) != (
            "NVWFO", 109, 114, 152, 4):
        raise AssertionError("Model states or reporting calendar changed")
    trials = [replay(s) for s in SEEDS]
    return {k: summarize([r[k] for r in trials]) for k in ("all", "VW")}


# Numeric regression fixture, rounded to eight decimals like the public JSON.
# Each row gives means for (one, two, switch), then three tuples in CONTRASTS
# order. Each tuple contains mean gain, Q1, median, Q3, wins and ties.
RECORDED = {
    ("all", "log"): (
        [.71652220, .67111270, .67221017],
        (.04540950, .04444600, .04562042, .04783167, 20, 0),
        (.04431202, .04331688, .04446853, .04714340, 20, 0),
        (-.00109747, -.00149029, -.00091686, -.00076377, 0, 0)),
    ("VW", "log"): (
        [1.23209270, 1.24239060, 1.23209270],
        (-.01029790, -.01835254, -.01025469, -.00166471, 4, 0),
        (0, 0, 0, 0, 0, 20),
        (.01029790, .00166471, .01025469, .01835254, 16, 0)),
    ("all", "brier"): (
        [.36349518, .35272339, .35337795],
        (.01077180, .01042175, .01074716, .01117049, 20, 0),
        (.01011724, .00976930, .01018548, .01059177, 20, 0),
        (-.00065456, -.00084690, -.00060360, -.00047613, 0, 0)),
    ("VW", "brier"): (
        [.67258296, .67833757, .67258296],
        (-.00575462, -.00932813, -.00591981, -.00090268, 4, 0),
        (0, 0, 0, 0, 0, 20),
        (.00575462, .00090268, .00591981, .00932813, 16, 0)),
}


def check(report):
    frames = {
        "all": (235490, [10536, 12602], [.00262854, .00244092, .00251684],
                [.00262854, .00244092, .00251684]),
        "VW": (4697, [195, 270], [.00130264, .00386149, .00130264],
               [.00548033, .00666511, .00548033]),
    }
    for key, expected in frames.items():
        r = report[key]
        if (r["n"], r["range"], r["orderGap"]["mean"],
                r["orderGap"]["meanAbsolute"]) != expected:
            raise AssertionError(f"Transition counts or calibration changed for {key}")
    for (key, metric), expected in RECORDED.items():
        block = report[key][metric]
        series = [block[MODELS[j]+"_vs_"+MODELS[i]] for i, j in CONTRASTS]
        actual = (block["means"], *((r["mean"], *r["q"], r["wins"], r["ties"])
                                    for r in series))
        if actual != expected:
            raise AssertionError(f"{key} {metric} replication changed: {actual}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify recorded values")
    args = parser.parse_args()
    report = evaluate()
    if args.check:
        check(report)
    print(json.dumps(dict(seeds=[SEEDS[0], SEEDS[-1]], models=MODELS, **report),
                     separators=(",", ":"), allow_nan=False))
