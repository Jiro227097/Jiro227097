"""Aomisaki: recompute the territory inputs and independently check the optimum.

Run python commercial/resources.py to verify or add --json for the input object.
The only link to the operational ledger is the frozen synthetic master and
W140–152 quantity with corrections received through W156. No realized future
sales, individual outcomes or latent propensities inform the allocation.

One block is ten consecutive synthetic facilities, ordered within each region.
This is a simulated road corridor. Neither travel times nor the order of the
blocks are inferred geography. Territory cuts may move inside a region. They
never split a block or change who is eligible. Each territory contains 4–8
blocks and employs 1–5 people. The old map has six blocks and two people each.

Demand per site = 2 visits + hospital + size >= 40 + no recent positive order,
with the last three terms being indicators. This is a planning assumption,
not an estimate of optimal frequency. Opportunity is the sum of the most
recent 13 fully closed weeks of volume and a 13-week size proxy, weighted
equally. It is an index, not an incremental unit forecast. A visit takes one
hour plus a block-specific travel allowance and 3 minutes per extra block
above four in its assigned territory. Use the weighted mean travel time
within each territory. This is aggregate planning, not route scheduling.

The optimizer minimizes missed visits weighted by relative opportunity per
visit plus 40 * fairness * sum(staff * (load - 1)^2). Load is requested hours
divided by capacity. The second term penalizes both idle and overloaded teams.
When the total requested hours change with the map, this is not exactly the
variance of load. Financial assumptions do not enter this objective.
"""
import argparse
import itertools
import json
from collections import Counter
from math import floor, isclose

if __package__:
    from . import generate as g
else:
    import generate as g


def blocks(ledger):
    if len(ledger['facilities']) != 720:
        raise ValueError('Expected 720 facilities')
    quantity = Counter()
    for order in ledger['orders']:
        if 140 <= order['week'] <= 152:
            quantity[order['facility_id']] += order['quantity']
    records = []
    for i, region in enumerate(g.REGIONS):
        roster = sorted((s for s in ledger['facilities'] if s['region'] == region),
                        key=lambda s: s['facility_id'])
        if len(roster) != 180:
            raise ValueError('Expected 180 sites per region')
        for j in range(18):
            sites = roster[10*j:10*j+10]
            old = f'T{1+3*i+j//6:02d}'
            if any(s['territory'] != old for s in sites):
                raise ValueError('Original territory order changed')
            visits = sum(2 + (s['kind'] == 'hospital') + (s['size'] >= 40)
                         + (quantity[s['facility_id']] == 0) for s in sites)
            potential = sum(13*s['size'] + quantity[s['facility_id']] for s in sites)/2
            minutes = (47, 34, 19, 26)[i] + ((7*j+3*i) % 13) - 6
            records.append([visits, potential, minutes])
    return records


def oracle(data, staff=24, align=True, fair=1, travel=1, freq=1):
    """Enumerate all regional partitions and staff triples, then convolve.

    This intentionally uses a different search from the browser's path DP.
    Numbers are the objective and not a recommendation for the headcount.
    """
    roster = [(max(10, floor(n*freq+.5)), q, m) for n, q, m in data['blocks']]
    average = sum(b[1] for b in roster)/sum(b[0] for b in roster)
    splits = [(a, b, 18-a-b) for a in range(4, 9) for b in range(4, 9)
              if 4 <= 18-a-b <= 8] if align else [(6, 6, 6)]
    frontier = {0: 0}
    for region in range(4):
        choices = Counter()
        for x, y, _ in splits:
            def unit(first, stop, workers):
                section = roster[region*18+first:region*18+stop]
                n = sum(b[0] for b in section)
                q = sum(b[1] for b in section)
                drive = sum(b[0]*b[2] for b in section)/n + 3*(len(section)-4)
                minutes = 60 + drive*travel
                capacity = workers*data['hoursPerRep']*60
                load = n*minutes/capacity
                missed = max(0, n-floor(capacity/minutes+1e-9))
                return missed*q/(n*average) + 40*fair*workers*(load-1)**2
            score = [{k: unit(lo, hi, k) for k in range(1, 6)} for lo, hi in
                     [(0, x), (x, x+y), (x+y, 18)]]
            for a, b, c in itertools.product(range(1, 6), repeat=3):
                value = score[0][a]+score[1][b]+score[2][c]
                choices[a+b+c] = min(choices.get(a+b+c, float('inf')), value)
        out = {}
        for n, best in frontier.items():
            for k, local in choices.items():
                out[n+k] = min(out.get(n+k, float('inf')), best+local)
        frontier = out
    return frontier[staff]


def snapshot():
    data = dict(blocks=blocks(g.snapshot(g.generate(seed=2027), 156)),
                hoursPerRep=118, salary=2.5, targetPay=.5, icTrials=2000)
    params = [dict(staff=24), dict(staff=29), dict(staff=29, align=False),
              dict(staff=18, freq=1.2, travel=1.25, fair=0),
              dict(staff=40, freq=.85, travel=.75, fair=2)]
    data['oracle'] = [[p, round(oracle(data, **p), 7)] for p in params]
    return data


def check(data):
    rows = data['blocks']
    assert len(rows) == 72 and all(n >= 20 and q > 0 and m > 0 for n, q, m in rows)
    assert all(free <= fixed+1e-8 for free, fixed in
               [(oracle(data, k), oracle(data, k, False)) for k in (18, 24, 29, 40)])
    for p, score in data['oracle']:
        assert isclose(oracle(data, **p), score, abs_tol=1e-6)
    raw = g.generate(seed=2027)
    base = g.snapshot(raw, 156)
    # A future revision and latent outcomes must not affect the input.
    raw['truth'] = []
    raw['orders'].append(dict(facility_id='F0001', week=154, as_of=157, quantity=99999))
    assert blocks(g.snapshot(raw, 156)) == rows
    planned = sum(s['size']*13 for s in base['facilities'])
    sold = sum(o['quantity'] for o in base['orders'] if 140 <= o['week'] <= 152)
    assert 2*sum(r[1] for r in rows) == planned+sold


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    frame = snapshot()
    check(frame)
    if args.json:
        print(json.dumps(frame, allow_nan=False, separators=(',', ':')))
    else:
        print('Verified 72 blocks and five independent cost minima.')
