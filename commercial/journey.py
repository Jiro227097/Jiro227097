"""Aomisaki field decisions, all on synthetic inputs. Run python commercial/journey.py.

* dose reuses the ten as-of quarterly cohorts in field.py and smooths the
  association within each selected group. The two worlds have separate
  eligibility lists. Neither a curve nor its slope measures a causal response.
* audit decomposes held-out log loss on five weekly states. The subgroups were
  chosen after seeing the aggregate. Paired intervals resample facilities,
  conditional on this fit and calendar. Seeds vary within one simulator.
* wait is a six-week competing-risk life table. Which event comes first?
  Counting time since entry avoids grouping people by a future follow-up.
* trial is an explicitly different, prospective synthetic experiment. It
  inherits the observable roster and contact history at week 156. It creates
  its own assignment and outcomes. No realized future, latent interest or
  simulator oracle is used for planning or for training a policy.

The clock is in weeks. No result identifies the best day to contact someone.
No records, consent or clinical actions from an actual company are involved.
"""
import argparse
import json
import math
from collections import Counter, defaultdict

import numpy as np

if __package__:
    from . import field, generate, sequence
else:
    import field
    import generate
    import sequence


SEED = 2027
KINDS = ("hospital", "clinic")
PHASES = ("early", "late")
FOLDS = 4
SLOTS = 60
SEEDS = 20
HORIZON = 6
BOOT = 2000


def _r(x):
    return round(float(x), 8)


def smooth(count):
    """Five-bin logistic curve. Penalize logit curvature, plus mild pooling.

    The fixed penalty is 4 * D2.T D2 + I on logits centered at a half-count
    stabilized pooled logit. It is a display smoother. Bins are ordinal,
    including the open 4+ category. Never draw an empty cell as an estimate.
    """
    n, y = count.T
    if (n < y).any() or (y < 0).any():
        raise ValueError("Numerator outside risk set")
    center = math.log((y.sum() + .5) / ((n-y).sum() + .5))
    d = np.diff(np.eye(5), n=2, axis=0)
    penalty = 4 * d.T @ d + np.eye(5)
    eta = np.full(5, center)
    # Newton iterations with a bounded step for sparse, separated cells.
    for _ in range(60):
        p = 1 / (1 + np.exp(-eta))
        score = y - n*p - penalty @ (eta - center)
        if np.max(np.abs(score)) < 1e-8:
            break
        step = np.linalg.solve(np.diag(n*p*(1-p)) + penalty, score)
        eta += step / max(1., np.max(np.abs(step)) / 2)
    else:
        raise ArithmeticError("Smoother did not converge")
    return [[int(m), int(k), _r(q) if m else None]
            for m, k, q in zip(n, y, p)]


def dose(raw):
    """Keep the same people and late-record rules as the published comparison."""
    roster = {s["facility_id"]: s for s in raw["facilities"]}
    cells = defaultdict(lambda: np.zeros((5, 2), dtype=int))
    for i, cut in enumerate(field.CUTS):
        phase = PHASES[i >= 5]
        for fid, visits, _, new, _ in field._windows(raw, cut):
            f = roster[fid]
            for k in ("all", f["kind"]):
                for r in ("all", f["region"]):
                    for p in ("all", phase):
                        cells[k, r, p][field.DOSE.index(visits)] += 1, int(new)
    return {k: {r: {p: smooth(cells[k, r, p]) for p in ("all", *PHASES)}
                for r in ("all", *generate.REGIONS)} for k in ("all", *KINDS)}


def _strata(raw):
    """Counts and paired held-out total losses per facility, with zero rows.

    Aggregate each facility before bootstrapping. A site in the evaluation
    risk set brings its whole history, including possible repeated visits.
    """
    train = sequence._panel(raw, sequence.TRAIN)
    _, _, p1, p2 = sequence._fit(train)
    test = sequence._panel(raw, sequence.END)
    a, b, y = sequence._events(test, sequence.START)
    i = np.where(test[:, sequence.START-2:-1] != sequence.O)[0]
    loss_a = -np.log(p1[b, y])
    loss_b = -np.log(p2[a, b, y])
    masks = {"All": np.ones_like(b, dtype=bool), "N": b == 0, "W": b == 2,
             "VW": (a == 1) & (b == 2), "WN": (a == 2) & (b == 0)}
    rows = np.zeros((len(test), len(masks), 3))
    for j, mask in enumerate(masks.values()):
        at = i[mask]
        rows[:, j, 0] = np.bincount(at, minlength=len(test))
        rows[:, j, 1] = np.bincount(at, loss_a[mask], minlength=len(test))
        rows[:, j, 2] = np.bincount(at, loss_b[mask], minlength=len(test))
    return list(masks), rows[rows[:, 0, 0] > 0]


def audit(raw):
    """Positive gain favors two weeks. Shares may be negative and overlap.

    The generator favors follow-up for up to two weeks after a webinar.
    An intervening blank week therefore creates a predictable opportunity for
    two-state memory. A different contact process may change that conclusion.
    """
    keys, rows = _strata(raw)
    totals = rows.sum(axis=0)
    delta = totals[:, 1] - totals[:, 2]
    gains = [delta / totals[:, 0]]
    for seed in range(SEED + 1, SEED + SEEDS):
        _, sample = _strata(generate.generate(seed))
        n, l1, l2 = sample.sum(axis=0).T
        gains.append((l1-l2) / n)
    # Shared bootstrap weights preserve both model pairing and the overlap
    # between VW and W or WN and N. Never add their shares together.
    rng = np.random.default_rng(2073)
    m = len(rows)
    weights = rng.multinomial(m, np.full(m, 1/m), size=BOOT)
    out = []
    for j, key in enumerate(keys):
        n, a, b = totals[j]
        bn, ba, bb = (weights @ rows[:, j]).T
        valid = bn > 0
        lo, hi = np.quantile((ba[valid]-bb[valid])/bn[valid], [.025, .975])
        repeated = np.asarray(gains)[:, j]
        out.append(dict(key=key, n=int(n), first=_r(a/n), second=_r(b/n),
                        gain=_r(delta[j]/n), lo=_r(lo), hi=_r(hi),
                        wins=int((repeated > 0).sum()), share=_r(delta[j]/delta[0]),
                        meanGain=_r(repeated.mean())))
    return out


def wait(raw):
    """Time to the FIRST of three events, with weeks as event times.

    The first webinar at a site opens one episode, provided the site is still
    order-free at that week's close. Include only anchors through W146 so
    every site has a full six-week window closed by W156. No right censoring
    before six weeks. The risk set drops a site after an order, a follow-up
    to the indexed professional or a new webinar (any professional).
    Orders precede contacts within a week. A follow-up in another episode
    is not counted. The chance of ordering *after* follow-up is not estimated.
    """
    closed = generate.snapshot(raw)
    first = field._first_orders(closed["orders"], sequence.END)
    by_site = defaultdict(dict)
    for e in closed["contacts"]:
        by_site[e["facility_id"]][e["week"]] = e
    exits = np.zeros((HORIZON, 3), int)
    enrolled = 0
    for fid, history in by_site.items():
        anchor = min((w for w, e in history.items() if e["kind"] == "webinar"),
                     default=math.inf)
        t = first.get(fid, math.inf)
        if anchor > sequence.END-HORIZON or t <= anchor:
            continue
        enrolled += 1
        for j in range(HORIZON):
            w = anchor + j + 1
            e = history.get(w, {})
            if t == w:
                exits[j, 1] += 1
            elif e.get("kind") == "webinar":
                exits[j, 2] += 1
            elif (e.get("kind") == "followup"
                  and e["hcp_id"] == history[anchor]["hcp_id"]):
                exits[j, 0] += 1
            else:
                continue
            break
    risk, survival, cif = enrolled, 1., np.zeros(3)
    result = []
    if not enrolled:
        return []
    for j, counts in enumerate(exits, start=1):
        if risk:
            cif += survival * counts / risk
            survival *= 1 - counts.sum() / risk
        result.append(dict(week=j, risk=int(risk), follow=int(counts[0]),
                           order=int(counts[1]), repeat=int(counts[2]),
                           cifFollow=_r(cif[0]), cifOrder=_r(cif[1]),
                           cifRepeat=_r(cif[2]), survival=_r(survival)))
        risk -= counts.sum()
    return result


def _trial_roster(raw):
    """Freeze the no-known-order list before generating any experiment data."""
    obs = generate.snapshot(raw, as_of=156)
    ordered = set(field._first_orders(obs["orders"], 156))
    visits = Counter(e["facility_id"] for e in obs["contacts"]
                     if e["week"] >= 144 and e["kind"] == "visit")
    roster = [(s["facility_id"], int(s["kind"] == "hospital"),
               int(visits[s["facility_id"]] >= 2)) for s in obs["facilities"]
              if s["facility_id"] not in ordered]
    return sorted(roster)


def _trial_draw(roster, seed):
    """Separate 13-week experiment. One randomized offer per eligible site.

    Both arms continue routine service. The intervention adds an invitation
    to a remote conversation. These response assumptions are deliberate,
    hypothetical inputs, not estimates from the campaign or visit models.
    The ITT estimand is a newly recorded first order in this synthetic trial.
    """
    hospital, active = np.array([r[1:] for r in roster]).T
    rng = np.random.default_rng(seed)
    # A binary offer, not actual receipt of a call. Independent assignment.
    offer = rng.binomial(1, .5, len(roster))
    base = .04 + .04*hospital + .08*active
    effect = .015 + .075*(1-active) - .02*hospital
    outcome = rng.binomial(1, base + offer*effect)
    return 2*hospital + active, offer, outcome


def _itt(arm, response):
    """Unadjusted risk difference and Newcombe interval from Wilson limits."""
    def limits(y):
        n = len(y)
        if not n:
            raise ValueError("Empty trial arm")
        p = y.mean()
        z = 1.95996398454
        center = (p + z*z/(2*n))/(1+z*z/n)
        half = z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
        return p, center-half, center+half

    pt, lt, ut = limits(response[arm == 1])
    pc, lc, uc = limits(response[arm == 0])
    d = pt-pc
    return dict(n=len(arm), nt=int(arm.sum()), nc=int((1-arm).sum()),
                treated=_r(pt), control=_r(pc), itt=_r(d),
                lo=_r(max(-1., d-math.hypot(pt-lt, uc-pc))),
                hi=_r(min(1., d+math.hypot(ut-pt, pc-lc))))


def _fit_fold(segment, treatment, y, train, test):
    """T-learner. Four prespecified strata. Partial pooling within each arm."""
    estimates = []
    for arm in (0, 1):
        ix = train & (treatment == arm)
        total = np.bincount(segment[ix], minlength=4)
        events = np.bincount(segment[ix], weights=y[ix], minlength=4)
        prior = (events.sum() + .5)/(total.sum() + 1)
        estimates.append(((events + 10*prior)/(total + 10))[segment[test]])
    return estimates


def _policies(segment, treatment, y, seed):
    """Evaluate policies by cross-fitting, scoring each site only out of fold.

    In each validation fold allocate 15 offers, separately by predicted uplift
    and by predicted untreated risk. Fractional assignment is the expectation
    over random tie breaks. The random comparator ignores all scores.
    The known randomization probability gives a doubly robust (AIPW) score.
    Report estimated additional first orders vs routine service at all sites.
    Unclipped Wald intervals are exploratory. They condition on the rankings
    and ignore uncertainty from learning them. Do not choose a winner on this
    same pilot and describe its value as a confirmatory trial result.
    """
    n = len(y)
    if n < SLOTS or SLOTS % FOLDS:
        raise ValueError("Invalid outreach budget")
    fold = np.random.default_rng(seed).permutation(n) % FOLDS
    z = defaultdict(list)
    for f in range(FOLDS):
        test = fold == f
        m0, m1 = _fit_fold(segment, treatment, y, ~test, test)
        t, observed = treatment[test], y[test]
        dr = m1 - m0 + 2*t*(observed-m1) - 2*(1-t)*(observed-m0)
        k = SLOTS//FOLDS
        for key, score in (("uplift", m1-m0), ("risk", m0), ("random", np.zeros(len(dr)))):
            threshold = np.sort(score)[-k]
            above, tied = score > threshold, score == threshold
            alloc = above.astype(float) + tied * ((k-above.sum())/tied.sum())
            if not np.isclose(alloc.sum(), k) or np.any(alloc > 1):
                raise AssertionError("Offer cap violated")
            z[key].append(alloc*dr)
    result = []
    for key, folds in z.items():
        values = np.concatenate(folds)
        gain = values.sum()
        width = 1.96 * math.sqrt(sum(len(v)*v.var(ddof=1) for v in folds))
        result.append(dict(key=key, k=SLOTS, gain=_r(gain),
                           lo=_r(gain-width), hi=_r(gain+width)))
    return result


def trial(raw):
    roster = _trial_roster(raw)
    seg, arm, y = _trial_draw(roster, 1562027)
    parts = []
    for name in KINDS:
        ix = (seg >= 2) == (name == "hospital")
        parts.append(dict(key=name, **_itt(arm[ix], y[ix])))
    return dict(**_itt(arm, y), segments=parts, policies=_policies(seg, arm, y, 549))


def snapshot():
    main = generate.generate(SEED)
    return dict(dose={"base": dose(main), "zero": dose(generate.generate(SEED, "null"))},
                wait=wait(main), trial=trial(main), audit=audit(main))


def check(data):
    """Regression, boundary, leakage, mass balance and split integrity checks."""
    report = {r["key"]: r for r in data["audit"]}
    if (report["All"]["n"], report["VW"]["n"], report["WN"]["n"]) != (11015, 236, 401):
        raise AssertionError("Wrong temporal split")
    if [report[k]["wins"] for k in ("All", "N", "W", "VW", "WN")] != [20, 20, 17, 3, 20]:
        raise AssertionError("Unexpected simulator sensitivity")
    np.testing.assert_allclose(
        [report["All"]["first"], report["All"]["second"], report["N"]["share"]],
        [.74038936, .69669002, .98943789], atol=1e-7)
    for row in report.values():
        if not row["lo"] < row["gain"] < row["hi"]:
            raise AssertionError("Check clustered interval")
    for world in data["dose"].values():
        for k in world:
            for r in world[k]:
                for p, group in world[k][r].items():
                    for n, y, rate in group:
                        if not (0 <= y <= n and (0 < rate < 1 if n else rate is None)):
                            raise AssertionError("Bad denominator or unsupported rate")
                    if p == "all":
                        full = np.array([x[:2] for x in group])
                        parts = [np.array([x[:2] for x in world[k][r][key]]) for key in PHASES]
                        np.testing.assert_array_equal(full, sum(parts))
        ref = lambda key, reg: np.array([x[:2] for x in world[key][reg]["all"]])
        np.testing.assert_array_equal(ref("all","all"), sum(ref(k,"all") for k in KINDS))
        np.testing.assert_array_equal(ref("all","all"), sum(ref("all",r) for r in generate.REGIONS))
    if data["dose"]["zero"]["all"]["all"]["all"][3][:2] != [508, 41]:
        raise AssertionError("Incorrect null comparison")
    for row in data["wait"]:
        masses = [row[k] for k in ("cifFollow", "cifOrder", "cifRepeat", "survival")]
        if min(masses) < 0 or not np.isclose(sum(masses), 1.):
            raise AssertionError("Competing risks exceed unit mass")
    # Same-week order preempts a contact. Follow-ups for another professional
    # are ineligible, and a second webinar ends the indexed episode.
    tiny = dict(facilities=[], hcps=[], marketing=[], contacts=[], orders=[])
    for i in range(4):
        tiny["contacts"].append(dict(week=5, facility_id=i, kind="webinar", hcp_id="a"))
        kind = "webinar" if i == 2 else "followup"
        tiny["contacts"].append(dict(week=6, facility_id=i, kind=kind, hcp_id="b" if i == 3 else "a"))
    tiny["orders"].append(dict(facility_id=0, as_of=10, week=6, quantity=1))
    r = wait(tiny)
    if [r[0][k] for k in ("order","repeat","follow")] != [1,1,1] or r[1]["risk"] != 1:
        raise AssertionError("Event precedence or episode mismatch")
    t = data["trial"]
    if t["n"] != 248 or t["nt"]+t["nc"] != 248 or sum(r["n"] for r in t["segments"]) != 248:
        raise AssertionError("Bad trial roster")
    fixture = generate.generate(SEED)
    fixture.pop("truth")
    fixture["orders"].append(dict(facility_id="F0010", week=150, as_of=157, quantity=1))
    fixture["contacts"].append(dict(facility_id="F0010", week=157, kind="visit"))
    if trial(fixture) != t:
        raise AssertionError("Future leaked into trial")
    seg, arm, y = _trial_draw(_trial_roster(fixture), 1562027)
    val = np.arange(len(y)) % 4 == 1
    pred = _fit_fold(seg, arm, y, ~val, val)
    y[val] = 1-y[val]
    np.testing.assert_array_equal(pred, _fit_fold(seg, arm, y, ~val, val))
    json.dumps(data, allow_nan=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print checked UI snapshot as JSON")
    args = parser.parse_args()
    result = snapshot()
    check(result)
    if args.json:
        print(json.dumps(result, separators=(",", ":"), allow_nan=False))
    else:
        print("Journey checks passed.")
        for row in result["audit"]:
            print(row["key"], row["n"], "gain", row["gain"], "wins", row["wins"])
