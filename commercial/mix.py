"""Quarterly spend scenarios on synthetic, weekly regional orders.

This is a conjugate linear model, not the separate PyMC study. Its intervals
condition on fixed decay, saturation and independent Gaussian errors. They
describe modeled differences in mean orders, not noisy actuals or causal lift.
"""

import numpy as np

if __package__:
    from . import generate as g
else:
    import generate as g

AS_OF, LAG, WARMUP, HORIZON = 156, 4, 52, 13
REFERENCE_DECAY = 0.50
DECAYS = (0.25, REFERENCE_DECAY, 0.75)
CHANNELS = ("webinar", "regional", "media", "email", "ondemand")
REGIONS = tuple(g.REGIONS)
PLANS = np.array([[30 + i, 25 - i / 2, 20 - i / 2, 5, 20] for i in range(11)])


def _panel(data):
    """Use dated snapshots only. Zero orders are implicit, spend must be complete."""
    view = g.snapshot(data, AS_OF)
    spend = np.full((AS_OF, len(REGIONS), len(CHANNELS)), np.nan)
    for row in view["marketing"]:
        key = (row["week"] - 1, REGIONS.index(row["region"]), CHANNELS.index(row["channel"]))
        if key[0] < 0 or not np.isnan(spend[key]):
            raise ValueError("Invalid or duplicate regional spend")
        spend[key] = row["spend"]
    if not np.isfinite(spend).all() or (spend < 0).any():
        raise ValueError("Invalid or incomplete spend panel")

    region = {r["facility_id"]: REGIONS.index(r["region"]) for r in view["facilities"]}
    orders = np.zeros((AS_OF - LAG, len(REGIONS)))
    # Every label closes within LAG weeks. Enforce the contract before using
    # the final closed values in earlier folds, rather than imputing late sales.
    for row in view["orders"]:
        w = row["week"]
        if not 1 <= w <= row["as_of"] <= w + LAG or row["quantity"] < 0:
            raise ValueError("Invalid order or revision outside closure window")
        if w <= len(orders):
            orders[w - 1, region[row["facility_id"]]] += row["quantity"]
    return spend, orders


def _adstock(spend, initial=0.0, *, decay=REFERENCE_DECAY):
    """Carry a fixed fraction of last week's stock into each new week."""
    carry = initial
    out = np.empty_like(spend, dtype=float)
    for i, current in enumerate(spend):
        carry = current + decay * carry
        out[i] = carry
    return out


def _controls(n):
    week = np.arange(1, n + 1) / 52
    t = np.column_stack((week, np.sin(2 * np.pi * week), np.cos(2 * np.pi * week)))
    return np.column_stack((np.tile(np.eye(len(REGIONS)), (n, 1)),
                            np.repeat(t, len(REGIONS), axis=0)))


def _regression(x, y, media=0):
    """Flat controls, b_media|s² ~ N(0,s² I), p(s²) proportional to 1/s².

    Marginal s² = penalized RSS / chi²(n - number of flat coefficients).
    Conditional coefficients have covariance s² times inverse precision.
    """
    penalty = np.zeros(x.shape[1])
    if media:
        penalty[-media:] = 1
    precision = x.T @ x + np.diag(penalty)
    mean = np.linalg.solve(precision, x.T @ y)
    rss = np.sum((y - x @ mean) ** 2) + penalty @ (mean ** 2)
    df = len(y) - x.shape[1] + media
    return mean, precision, rss, df


def _draws(fit):
    mean, precision, rss, df = fit
    rng = np.random.default_rng(2027)
    z = rng.standard_normal((len(mean), 16384))
    scale = np.sqrt(rss / rng.chisquare(df, size=z.shape[1]))
    return mean[:, None] + np.linalg.solve(np.linalg.cholesky(precision).T, z) * scale


def _features(spend, stock, train_end):
    # All normalization terms come from the training window alone.
    window = slice(WARMUP, train_end)
    half = 2 * spend[window].mean(axis=(0, 1))
    if (half <= 0).any():
        raise ValueError("Each channel needs positive training spend")
    train = stock[window] / (stock[window] + half)
    center = train.mean(axis=(0, 1))
    scale = train.std(axis=(0, 1))
    scale = np.where(scale > 1e-10, scale, 1.0)

    def transform(values):
        return (values / (values + half) - center) / scale

    return transform


def _support(spend, scenarios):
    """Standardized nearest 13-week spend mix in each region, worst region wins.

    Calibrate distances against other non-overlapping windows. A warning
    indicates unusual spend, not a statistical test of identifiability.
    """
    history = np.lib.stride_tricks.sliding_window_view(spend, HORIZON, axis=0).mean(-1)
    scale = history.std(axis=(0, 1)).clip(min=1)

    def distance(a):
        return np.linalg.norm((a[:, None] - history[None, :]) / scale, axis=-1)

    pair = distance(history)
    ix = np.arange(len(history))
    pair[np.abs(ix[:, None] - ix) < HORIZON] = np.inf
    limit = np.quantile(pair.min(axis=1).max(axis=1), 0.95)
    scores = distance(scenarios).min(axis=1).max(axis=1)
    # Similar total distance may still conceal extrapolation in one channel.
    outside = (scenarios < history.min(axis=0)) | (scenarios > history.max(axis=0))
    flags = [[f"{REGIONS[r]}/{CHANNELS[c]}" for r, c in np.argwhere(mask)]
             for mask in outside]
    return scores, limit, flags


def _fit_decay(spend, orders, weekly, decay):
    """Refit every fold with the same history, controls and saturation rule."""
    stock = _adstock(spend, decay=decay)
    controls = _controls(AS_OF).reshape(AS_OF, len(REGIONS), -1)
    folds = []
    for cutoff in (113, 126, 139, AS_OF):
        end = cutoff - LAG
        tr = slice(WARMUP, end)
        transform = _features(spend, stock, end)
        design = np.concatenate((controls, transform(stock)), axis=2)
        y = orders[tr].ravel()
        fit = _regression(design[tr].reshape(len(y), -1), y, len(CHANNELS))
        if cutoff == AS_OF:
            break
        test = slice(cutoff, cutoff + HORIZON)
        baseline = _regression(controls[tr].reshape(len(y), -1), y)

        def mae(x, coef):
            return float(np.mean(np.abs(orders[test] - x[test] @ coef)))

        folds.append(dict(as_of=cutoff, train_end=end, test_start=cutoff + 1,
                          test_end=cutoff + HORIZON, mae=mae(design, fit[0]),
                          baseline_mae=mae(controls, baseline[0])))

    future = np.broadcast_to(weekly, (HORIZON, len(weekly), len(REGIONS), len(CHANNELS)))
    exposures = transform(_adstock(future, stock[-1], decay=decay)).sum(axis=(0, 2))
    # Identical controls cancel in the contrast. All scenarios share each draw.
    diff = exposures - exposures[0]
    delta = diff @ fit[0][-len(CHANNELS):]
    lo, hi = np.quantile(diff @ _draws(fit)[-len(CHANNELS):], [0.05, 0.95], axis=1)
    plans = [dict(step=i, delta=round(float(delta[i]), 2),
                  lo=round(float(lo[i]), 2), hi=round(float(hi[i]), 2))
             for i in range(len(weekly))]
    errors = {k: round(float(np.mean([f[k] for f in folds])), 3)
              for k in ("mae", "baseline_mae")}
    for fold in folds:
        for k in errors:
            fold[k] = round(fold[k], 3)
    return dict(decay=decay, plans=plans, folds=folds, **errors)


def analyze(data):
    """Compare prespecified carryover assumptions, retaining the 50% reference.

    Spend input is in yen. Slider amounts are millions of yen per quarter,
    spread equally over weeks and regions. Holdouts condition on actual spend.
    Each interval is conditional on its own decay. The scenarios do not form
    a posterior distribution over decay, and MAE does not select the reference.
    """
    spend, orders = _panel(data)
    weekly = PLANS[:, None, :] * 1e6 / (HORIZON * len(REGIONS))
    scores, limit, flags = _support(spend, weekly)
    fits = {d: _fit_decay(spend, orders, weekly, d) for d in DECAYS}
    ref = fits[REFERENCE_DECAY]
    plans = [dict(ref["plans"][i], spend=p.tolist(),
                  supported=bool(scores[i] <= limit and not flags[i]),
                  outside=flags[i], distance=round(float(scores[i]), 4))
             for i, p in enumerate(PLANS)]
    sensitivity = [{key: fit[key] for key in ("decay", "mae", "plans")}
                   for fit in fits.values()]
    return dict(channels=list(CHANNELS), plans=plans, folds=ref["folds"], weeks=HORIZON,
                support_limit=round(float(limit), 4), mae=ref["mae"],
                baseline_mae=ref["baseline_mae"], sensitivity=sensitivity)
