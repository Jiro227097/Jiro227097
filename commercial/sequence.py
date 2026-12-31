"""Weekly, facility-level Markov chains for closed synthetic CRM records.

N = no contact, V = visit, W = webinar, F = follow-up, O = first order.
A positive order precedes any contact that week. O is absorbing by design.
The same facility may engage different professionals across adjacent weeks.

Replay uses a uniform four-week reporting lag for *all* weekly states. Model
parameters freeze at W113 on W1..109. The score for W114 uses only W112 and
W113 as history (closed at W117); its label closes at W118. This evaluates
transitions in a finalized ledger, not live nowcasts of unreported orders.
"""
import numpy as np

if __package__:
    from .generate import snapshot
else:
    from generate import snapshot

STATES = "NVWFO"
CONTACTS = {"visit": 1, "webinar": 2, "followup": 3}
O = STATES.index("O")
TRAIN, LAG, END, H = 109, 4, 152, 13
START = TRAIN + LAG + 1
ALPHA, BACKOFF = .5, 10.0


def _panel(raw, end):
    """Row per site. Week k is column k-1. Ignore all weeks after end."""
    view = snapshot(raw, as_of=end + LAG)
    ids = [r["facility_id"] for r in view["facilities"]]
    index = {site: i for i, site in enumerate(ids)}
    if len(index) != len(ids):
        raise ValueError("Duplicate facility")
    x = np.zeros((len(ids), end), dtype=int)
    for e in view["contacts"]:
        w = e["week"]
        if w > end:
            continue
        i = index[e["facility_id"]]
        if w < 1 or x[i, w-1] or e["kind"] not in CONTACTS:
            raise ValueError("Expected at most one known contact per site-week")
        x[i, w-1] = CONTACTS[e["kind"]]
    for r in view["orders"]:
        w = r["week"]
        if w > end:
            continue
        if not 1 <= w <= r["as_of"] <= w + LAG or r["quantity"] < 0:
            raise ValueError("Invalid order or correction after final closure")
        if r["quantity"] > 0:
            x[index[r["facility_id"]], w-1] = O
    x[np.maximum.accumulate(x == O, axis=1)] = O
    return x


def _events(x, start):
    """All models use identical at-risk rows with two observed history weeks."""
    prior = x[:, start-3:-2]
    current = x[:, start-2:-1]
    target = x[:, start-1:]
    active = current != O
    return prior[active], current[active], target[active]


def _fit(x):
    a, b, c = _events(x, 3)
    if not len(c):
        raise ValueError("No eligible training transitions")
    triples = np.zeros((O, O, O+1), dtype=np.int64)
    np.add.at(triples, (a, b, c), 1)
    counts = triples.sum(axis=0)
    base = (counts.sum(axis=0) + ALPHA) / (len(c) + (O+1)*ALPHA)
    first = np.eye(O+1)
    first[:O] = (counts + ALPHA) / (counts.sum(axis=1, keepdims=True) + (O+1)*ALPHA)
    # A never-seen pair backs off exactly to its current-state row.
    second = (triples + BACKOFF * first[:O]) / (triples.sum(axis=2, keepdims=True) + BACKOFF)
    return triples, base, first, second


def _horizons(base, first, second, h):
    # P^h extracts the chance of hitting the absorbing state by week h.
    # For pairs, (a,b) -> (b,c); integrate over all still-active histories.
    q = np.zeros((O, O))
    for _ in range(h):
        q = second[:, :, O] + np.einsum("abc,bc->ab", second[:, :, :O], q)
    return 1 - (1 - base[O])**h, np.linalg.matrix_power(first, h)[:, O], q


def _score(x, start, probabilities, horizons):
    """One-step log loss (nats); separate binary Brier score at quarter ends."""
    base, first, second = probabilities
    a, b, c = _events(x, start)
    if not len(c):
        raise ValueError("No eligible evaluation transitions")
    names = ("base", "first", "second")
    ps = (base[c], first[b, c], second[a, b, c])
    loss = {k: round(float(-np.log(p).mean()), 8) for k, p in zip(names, ps)}

    # Non-overlapping W114..126, W127..139, W140..152; no teacher forcing
    # within the forecast horizon. Sites may reappear across quarters.
    ends = np.arange(start + H - 2, x.shape[1], H)
    risk = x[:, ends-H] != O
    prior, now = x[:, ends-H-1][risk], x[:, ends-H][risk]
    hit = x[:, ends][risk] == O
    p0, p1, p2 = horizons
    brier = {k: round(float(np.mean((p-hit)**2)), 8)
             for k, p in zip(names, (p0, p1[now], p2[prior, now]))}
    brier.update(n=len(hit), observed=int(hit.sum()))
    return len(c), loss, brier


def analyze(raw):
    """Fit once. Return exact transition counts and rounded probabilities."""
    triples, base, first, second = _fit(_panel(raw, TRAIN))
    predictions = base, first, second
    horizons = _horizons(*predictions, H)
    test_n, loss, brier = _score(_panel(raw, END), START, predictions, horizons)
    counts = np.vstack((triples.sum(axis=0), np.zeros(O+1, dtype=int)))
    pairs = [dict(key=STATES[a]+STATES[b], n=int(triples[a, b].sum()),
                  counts=triples[a, b].tolist(), p=second[a, b].round(8).tolist(),
                  order13=round(float(horizons[2][a, b]), 8))
             for a in range(O) for b in range(O)]
    return dict(states=list(STATES), train_end=TRAIN, as_of=TRAIN+LAG,
                test_start=START, test_end=END, close=END+LAG, horizon=H,
                counts=counts.tolist(), n=counts.sum(axis=1).tolist(),
                matrix=first.round(8).tolist(), order13=horizons[1].round(8).tolist(),
                pairs=pairs, train_n=int(counts.sum()), test_n=test_n,
                loss=loss, brier13=brier)
