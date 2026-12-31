"""Describe the path to a first order in a synthetic facility panel.

At a quarterly decision date, freeze observable features and eligibility. Reopen
the order ledger 17 weeks later solely to score the next 13 weeks. An order
backdated to the lookback can invalidate a *new* order, but cannot retroactively
remove a facility from the risk set a planner would have seen.

The path summary is a state expansion: keep track of a recent visit when a
webinar occurs, then tabulate transitions to follow-up from the two states.
These are descriptive probabilities, not estimates of the effect of outreach.
"""
from collections import defaultdict

import numpy as np

if __package__:
    from .generate import snapshot
else:
    from generate import snapshot

WINDOW = 13
LAG = 4
CUTS = tuple(range(22, 140, WINDOW))
BOOTSTRAPS = 2_000
DOSE = ("0", "1", "2", "3", "4+")
PATHS = ("VWF", "VW", "WF", "W", "other")
TRANSITIONS = ("webinar", "prior", "afterV", "noV")
KEYS = DOSE + PATHS + TRANSITIONS


def _exposures(events, cut):
    """One path per facility-window. Use the earliest fully observed webinar.

    V and F are flags in the two weeks before/after this webinar, for the
    same contact. No same-week ties. Visits count across all contacts at a
    facility, including weeks outside the narrower webinar anchor interval.
    """
    events = [e for e in events if cut - WINDOW < e["week"] <= cut]
    visits = sum(e["kind"] == "visit" for e in events)
    dose = DOSE[min(visits, 4)]
    anchors = (e for e in events if e["kind"] == "webinar"
               and cut - WINDOW + 3 <= e["week"] <= cut - 2)
    anchor = min(anchors, key=lambda e: (e["week"], e["event_id"]), default=None)
    if anchor is None:
        return dose, "other"
    gaps = {(e["kind"], e["week"] - anchor["week"]) for e in events
            if e["hcp_id"] == anchor["hcp_id"]}
    visit = any(("visit", d) in gaps for d in (-2, -1))
    follow = any(("followup", d) in gaps for d in (1, 2))
    return dose, ("V" if visit else "") + "W" + ("F" if follow else "")


def _first_orders(ledger, through):
    dates = {}
    for order in ledger:
        site, week = order["facility_id"], order["week"]
        if week <= through and order["quantity"] > 0:
            dates[site] = min(week, dates.get(site, week))
    return dates


def _windows(data, cut):
    observed = snapshot(data, as_of=cut)
    known = _first_orders(observed["orders"], cut)
    contacts = defaultdict(list)
    for e in observed["contacts"]:
        if e["week"] > cut - WINDOW:
            contacts[e["facility_id"]].append(e)
    end = cut + WINDOW
    closed = snapshot(data, as_of=end + LAG)
    final = _first_orders(closed["orders"], end)
    for f in observed["facilities"]:
        site = f["facility_id"]
        if site in known:
            continue
        dose, path = _exposures(contacts[site], cut)
        first = final.get(site)
        late = first is not None and first <= cut
        yield site, dose, path, first is not None and not late, late


def _counts(data, cuts):
    """Facility x stratum x (trial, event). Keep cluster boundaries intact."""
    rows = defaultdict(lambda: np.zeros((len(KEYS), 2), dtype=np.int64))
    late = 0
    for cut in cuts:
        for site, dose, path, new, backdated in _windows(data, cut):
            bucket = rows[site]
            late += backdated
            for key in (dose, path):
                bucket[KEYS.index(key)] += (1, new)
            bucket[KEYS.index("webinar")] += (1, path != "other")
            if path != "other":
                prior = path.startswith("V")
                bucket[KEYS.index("prior")] += (1, prior)
                bucket[KEYS.index("afterV" if prior else "noV")] += (1, path.endswith("F"))
    counts = np.array([rows[site] for site in sorted(rows)], dtype=np.int64)
    return counts.reshape(-1, len(KEYS), 2), late


def _interval(rates):
    valid = rates[np.isfinite(rates)]
    if not len(valid):
        return None, None
    return tuple(round(float(x), 6) for x in np.quantile(valid, (0.025, 0.975)))


def _summarize(data, cuts=CUTS):
    counts, late = _counts(data, cuts)
    k = len(counts)
    totals = counts.sum(axis=0)
    # Same draw for every row in the table. Conditional on these region/time
    # shocks, each sampled facility brings ALL of its eligible windows.
    rates = np.full((BOOTSTRAPS, len(KEYS)), np.nan)
    if k:
        rng = np.random.default_rng(1127)
        draws = rng.multinomial(k, np.full(k, 1 / k), size=BOOTSTRAPS)
        boot = (draws @ counts.reshape(k, -1)).reshape(BOOTSTRAPS, len(KEYS), 2)
        denom, numer = boot[:, :, 0], boot[:, :, 1]
        np.divide(numer, denom, out=rates, where=denom > 0)
    distinct = np.count_nonzero(counts[:, :, 0], axis=0)
    # Suppress degenerate empirical intervals, e.g. no observed successes.
    usable = (distinct >= 2) & (totals[:, 1] > 0) & (totals[:, 1] < totals[:, 0])

    def row(key):
        i = KEYS.index(key)
        n, success = map(int, totals[i])
        lo, hi = _interval(rates[:, i]) if usable[i] else (None, None)
        return {"key": key, "k": int(distinct[i]), "n": n,
                "to" if key in TRANSITIONS else "first": success,
                "rate": round(success / n, 6) if n else None,
                "lo": lo, "hi": hi}

    def contrast(left, right):
        # A site can change bins across quarters. Subtract within the same
        # resample rather than treating the two rates as independent.
        i, j = KEYS.index(left), KEYS.index(right)
        diff = lo = hi = None
        if totals[i, 0] and totals[j, 0]:
            diff = round(float(totals[i, 1] / totals[i, 0] - totals[j, 1] / totals[j, 0]), 6)
            if usable[i] and usable[j]:
                lo, hi = _interval(rates[:, i] - rates[:, j])
        return {"diff": diff, "lo": lo, "hi": hi}

    n, first = totals[:len(DOSE)].sum(axis=0)
    return {"n": int(n), "facilities": k, "first": int(first), "late": late,
            "dose": list(map(row, DOSE)), "paths": list(map(row, PATHS)),
            "transitions": list(map(row, TRANSITIONS)),
            "contrasts": {"third": contrast("3", "2"), "follow": contrast("VWF", "VW")}}


def analyze(main, zero):
    """Run identical landmark rules in two worlds, not a paired causal contrast.

    Every quarter has its own as-known eligible roster. The four dates at the
    top of the output describe the final window as a worked example.
    """
    cut = CUTS[-1]
    return {"cuts": list(CUTS), "start": cut - WINDOW + 1, "cut": cut,
            "end": cut + WINDOW, "close": cut + WINDOW + LAG,
            "main": _summarize(main), "zero": _summarize(zero)}
