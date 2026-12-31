"""Recreate the public case from seeds. Only this module writes the HTML snapshot."""
import argparse
import collections
import csv
import json
from pathlib import Path
import random
import re

import generate as g
import field
import mix

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "docs" / "commercial" / "index.html"
BLOCK = re.compile(r'(<script id="study-data" type="application/json">)(.*?)(</script>)', re.S)
SEED = 2027


def pools(obs):
    """Disjoint scenario pools, not a prediction of who will attend a future event."""
    rng = random.Random(9041)
    counts = collections.Counter(e["facility_id"] for e in obs["contacts"]
                                 if e["kind"] == "visit" and 144 <= e["week"] <= 156)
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
    obs = g.snapshot(base, 156)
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
