"""Recreate the public case from seeds. Only this module writes the HTML snapshot."""
import argparse
import collections
import csv
import json
from pathlib import Path
import random
import re

if __package__:
    from . import field, mix, sequence
    from . import generate as g
else:
    import field
    import generate as g
    import mix
    import sequence

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "docs" / "commercial" / "index.html"
BLOCK = re.compile(r'(<script id="study-data" type="application/json">)(.*?)(</script>)', re.S)
SEED = 2027
VISIT_START = g.CUTOFF - 12


def coverage(data):
    """Pool by summing stratum counts, not by averaging percentages.

    The denominator includes sites with no activity. Reach means any recorded
    contact, including webinar attendance, not permission to contact a site.
    """
    obs = g.snapshot(data, g.CUTOFF)
    buyers = {o["facility_id"] for o in obs["orders"] if o["quantity"] > 0}
    reached, visits = set(), collections.Counter()
    for event in obs["contacts"]:
        if event["week"] >= VISIT_START:
            fid = event["facility_id"]
            reached.add(fid)
            if event["kind"] == "visit":
                visits[fid] += 1

    def tally(sites):
        bins = [0, 0, 0, 0]
        for fid in sites:
            bins[min(3, visits[fid])] += 1
        return dict(n=len(sites), visits=bins, reachable=len(sites & reached))

    groups = {(r, k): set() for r in g.REGIONS for k in ("hospital", "clinic")}
    roster = set()
    for site in obs["facilities"]:
        fid = site["facility_id"]
        if fid in roster:
            raise ValueError("Duplicate facility in coverage roster")
        roster.add(fid)
        groups[site["region"], site["kind"]].add(fid)
    if (buyers | reached) - roster:
        raise ValueError("Unlisted facility in coverage records")
    return dict(start=VISIT_START, end=g.CUTOFF, rows=[
        dict(region=r, kind=k, all=tally(sites), eligible=tally(sites - buyers))
        for (r, k), sites in groups.items()
    ])


def pools(obs):
    """Disjoint scenario pools, not a prediction of who will attend a future event."""
    rng = random.Random(9041)
    counts = collections.Counter(e["facility_id"] for e in obs["contacts"]
                                 if e["kind"] == "visit" and VISIT_START <= e["week"] <= g.CUTOFF)
    facilities = obs["facilities"]
    has_order = {o["facility_id"] for o in obs["orders"] if o["quantity"] > 0}
    regions = []
    for r in sorted({f["region"] for f in facilities}):
        roster = sorted(f["facility_id"] for f in facilities if f["region"] == r)
        rng.shuffle(roster)
        # Protect the maximum visit quotas across policies before modelling attendance.
        new = [f for f in roster if counts[f] == 0][:10]
        third = [f for f in roster if counts[f] == 2][:10]
        reserve = set(new + third)
        # Opt-in is a simulated condition for this company, not inferred from visit count.
        follow = [f for f in roster if f not in reserve and rng.random() < .65][:45]
        if len(set(roster)) != 180 or len(set(new + third + follow)) != 65:
            raise ValueError(f"Insufficient distinct candidates in {r}. Revisit the quotas.")
        regions.append(dict(region=r, new=new, third=third, follow=follow,
                            without_order=len(set(roster) - has_order)))
    return regions


def report(export=None):
    base = g.generate(seed=SEED, world="base")
    obs = g.snapshot(base, g.CUTOFF)
    if export is not None:
        export.mkdir(parents=True, exist_ok=True)
        for key in ("facilities", "hcps", "orders", "contacts", "marketing"):
            rows = obs[key]
            with (export / f"{key}.csv").open("x", encoding="utf-8", newline="") as file:
                out = csv.DictWriter(file, fieldnames=list(rows[0]))
                out.writeheader()
                out.writerows(rows)
    return {
        "product": "AM-01", "seed": SEED, "cut": 156, "end": 169,
        "counts": {k: len(obs[k]) for k in ("facilities", "hcps", "contacts", "orders", "marketing")},
        "regions": pools(obs),
        "coverage": coverage(base),
        "sequence": sequence.analyze(base),
        "mix": mix.analyze(base),
        "field": field.analyze(base, g.generate(seed=SEED, world="null"))
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true", help="Refresh the embedded snapshot")
    p.add_argument("--export", type=Path, help="Export the five W156 input tables to an empty folder")
    args = p.parse_args()
    data = report(args.export)
    html = PAGE.read_text(encoding="utf-8")
    if len(BLOCK.findall(html)) != 1:
        raise ValueError("Expected exactly one study-data block")
    payload = json.dumps(data, separators=(",", ":"), allow_nan=False, sort_keys=True).replace("<", r"\u003c")
    if args.write:
        PAGE.write_text(BLOCK.sub(lambda m: m[1]+payload+m[3], html), encoding="utf-8")
    elif BLOCK.search(html)[2] != payload:
        raise SystemExit("Embedded data differ. Review the change before running --write.")
    print("Verified W156 snapshot", data["counts"])


if __name__ == "__main__":
    main()
