"""Aomisaki, five channels. Refit the public weekly panel and audit the allocator.

    python commercial/invest.py                 # deterministic tests (NumPy)
    python commercial/invest.py --json          # compact browser parameters
    python commercial/invest.py --pymc          # separate PyMC posterior check

Quarterly inputs are millions of yen before equal division across 4 regions
and 13 weeks. Training is W53..152, spending is known through W156. No future
contacts, orders or latent scores enter the design. The reference is a linear
Gaussian model with fixed 50% carryover and saturation, an unknown scale and
five conditional normal priors. The browser uses its exact Student-t contrasts.
Intervals concern expected volumes conditional on this model. They exclude
order noise, model choice, selection over allocations and causal identification.
"""
import argparse
import json
import math
import numpy as np

if __package__:
    from . import generate, mix
else:
    import generate, mix


BASE = np.array([30., 25., 20., 5., 20.])
M = 5
DECAY = .5
WEEKS = 13
N = 4
PER = 1e6 / (N * WEEKS)


def _t95(df):
    """Exact CDF by integration of cos(theta)^(df-1) for positive odd df."""
    if df < 1 or df % 2 != 1:
        raise ValueError("Expected an odd number of degrees of freedom")
    lo, hi = 0., 10.
    for _ in range(55):
        x = (lo + hi) / 2
        angle = math.atan(x / math.sqrt(df))
        num, den = angle, math.pi / 2
        c = math.cos(angle)
        cross = math.sin(angle) * c
        for k in range(2, df, 2):
            num = ((k - 1) * num + cross) / k
            den *= (k - 1) / k
            cross *= c*c
        if num / den < .9:
            lo = x
        else:
            hi = x
    return hi


def _prepare(data):
    spend, orders = mix._panel(data)
    train = slice(52, 152)
    stock = mix._adstock(spend, decay=DECAY)
    half = 2 * spend[train].mean((0, 1))
    response = stock[train] / (stock[train] + half)
    center, scale = response.mean((0, 1)), response.std((0, 1))
    if np.any(half <= 0) or np.any(scale <= 1e-10):
        raise ValueError("Every series needs positive, varying historical spend")
    controls = mix._controls(169).reshape(169, N, -1)
    x = np.concatenate((controls[train], (response - center) / scale), 2)
    X = x.reshape(-1, x.shape[-1])
    y = orders[train].ravel()

    def design(plan):
        weekly = np.broadcast_to(np.asarray(plan) * PER, (WEEKS, N, M))
        z = mix._adstock(weekly, stock[-1], decay=DECAY)
        cols = (z / (z + half) - center) / scale
        return np.r_[controls[156:].sum((0, 1)), cols.sum((0, 1))]

    # Independent least squares via five penalty rows. Keep full covariance.
    augmented = np.vstack([X, np.pad(np.eye(M), ((0, 0), (X.shape[1] - M, 0)))])
    target = np.r_[y, np.zeros(M)]
    mu = np.linalg.lstsq(augmented, target, rcond=None)[0]
    residual = augmented @ mu - target
    df = len(target) - len(mu)
    scatter = np.linalg.inv(augmented.T @ augmented) * (residual @ residual) / df
    _, limit, _ = mix._support(spend, BASE[None, None, :] * PER)
    # A regional 13-week spend sum ×4, in whole yen. Same distance metric
    # as mix._support. Preserve every historical five-channel combination.
    hist = np.lib.stride_tricks.sliding_window_view(spend, WEEKS, axis=0)
    hy = np.rint(hist.sum(-1) * N).astype(np.int64)
    reference = design(BASE)
    out = dict(
        base=BASE.astype(int).tolist(), baseUnits=float(reference @ mu),
        df=df, q95=_t95(df), decay=DECAY, channels=list(mix.CHANNELS),
        beta=mu[-M:].tolist(), scatter=scatter[-M:, -M:].tolist(),
        half=half.tolist(), scale=scale.tolist(), stock=stock[-1].tolist(),
        limit=float(limit), history=hy.transpose(1, 0, 2).tolist(),
        spread=hy.std((0, 1)).tolist(), lower=hy.min(0).tolist(),
        upper=hy.max(0).tolist(),
    )
    return out, X, y, design, mu, scatter


def snapshot():
    """All deterministic quantities needed for custom allocations in-browser."""
    return _prepare(generate.generate(seed=2027))[0]


def _check(bundle):
    out, X, y, design, mu, scatter = bundle
    beta, prec, rss, df = mix._regression(X, y, M)
    np.testing.assert_allclose(mu, beta, atol=1e-8)
    np.testing.assert_allclose(scatter, np.linalg.inv(prec)*rss/df, atol=1e-7)
    if df != 393 or not math.isclose(out['q95'], 1.648740113636835, abs_tol=1e-10):
        raise AssertionError('Check t critical value and training cutoff')
    # Check all published increase scenarios and the fixed-total cut.
    spend, orders = mix._panel(generate.generate(seed=2027))
    scenarios = np.vstack((mix.PLANS, [24, 28, 23, 5, 20]))
    weekly = scenarios[:, None, :] * PER
    plans = mix._fit_decay(spend, orders, weekly, DECAY)['plans']
    distance, limit, outside = mix._support(spend, weekly)
    h = np.array(out['history'])
    for i, budget in enumerate(scenarios):
        delta = (design(budget) - design(BASE)) @ mu
        np.testing.assert_allclose(delta, plans[i]['delta'], atol=.0051)
        nearest = np.linalg.norm((h - budget * 1e6) / out['spread'], axis=2)
        np.testing.assert_allclose(nearest.min(axis=1).max(), distance[i], atol=1e-9)
    if outside[0] or distance[0] > limit or not outside[-1]:
        raise AssertionError('Check historical support for the cut and reference')
    json.dumps(out, allow_nan=False)


def _pymc(bundle):
    """Fit the model by NUTS using the data likelihood, not posterior inputs.

    log(sigma) has a flat prior. Seven controls also have flat priors. Residualize
    the five media columns against the control space to improve NUTS scaling.
    With flat controls this has a constant Jacobian. Back-transform before
    comparing coefficients and held-out planning contrasts with exact solutions.
    """
    import arviz as az
    import pymc as pm

    out, X, y, design, mu, scatter = bundle
    ctrl, channels = X[:, :-M], X[:, -M:]
    Q, R = np.linalg.qr(ctrl, mode="reduced")
    projection = Q.T @ channels
    residualized = channels - Q @ projection
    nroot = math.sqrt(len(y))
    unit = 100.  # sample in hundreds of units for conditioning
    offset = Q.T @ (y / unit)
    centered = y / unit - Q @ offset
    with pm.Model():
        a = pm.Flat("a", shape=ctrl.shape[1], initval=np.zeros(ctrl.shape[1]))
        log_sd = pm.Flat("log_sd", initval=0.)
        sigma = pm.math.exp(log_sd)
        b = pm.Normal("media", mu=0, sigma=sigma, shape=M)
        fitted = pm.math.dot(Q*nroot, a) + pm.math.dot(residualized, b)
        pm.Normal("regional_week", mu=fitted, sigma=sigma, observed=centered)
        trace = pm.sample(draws=1200, tune=1000, chains=4, cores=1,
                          random_seed=2027, target_accept=.92, init='adapt_diag',
                          progressbar=False, return_inferencedata=True)
    posterior = trace.posterior
    a = posterior.a.values.reshape(-1, ctrl.shape[1])
    b = posterior.media.values.reshape(-1, M)
    raw = np.linalg.solve(R, (a*nroot + offset - b @ projection.T).T).T
    draws = np.column_stack((raw, b)) * unit
    covariance = scatter * out['df'] / (out['df'] - 2)
    # Include an absolute forecast and both directions of the funding move.
    # These are computed for the same draw, keeping dependencies intact.
    ref = design(BASE)
    contrast = np.vstack([np.eye(len(mu)), ref, design([24, 28, 23, 5, 20])-ref,
                          design([40, 20, 15, 5, 20])-ref])
    exact_sd = np.sqrt(np.diag(contrast @ covariance @ contrast.T))
    values = draws @ contrast.T
    z = (values.mean(0) - contrast @ mu) / exact_sd
    sd_error = values.std(0, ddof=1) / exact_sd - 1
    report = dict(pymc=pm.__version__, arviz=az.__version__, chains=4,
                  draws_per_chain=1200, tune=1000,
                  divergences=int(trace.sample_stats.diverging.sum().item()),
                  max_rhat=float(az.rhat(trace).to_array().max(skipna=False).item()),
                  min_bulk_ess=float(az.ess(trace, method='bulk').to_array().min(skipna=False).item()),
                  min_tail_ess=float(az.ess(trace, method='tail').to_array().min(skipna=False).item()),
                  max_mean_error_in_sd=float(np.max(np.abs(z))),
                  max_relative_sd_error=float(np.max(np.abs(sd_error))),
                  base_cut_increase=list(map(float, values.mean(0)[-3:])))
    print(json.dumps(report, indent=2, allow_nan=False))
    if not (report['divergences'] == 0 and report['max_rhat'] < 1.01
            and min(report['min_bulk_ess'], report['min_tail_ess']) > 400
            and report['max_mean_error_in_sd'] < .12
            and report['max_relative_sd_error'] < .10):
        raise RuntimeError("MCMC diagnostics or exact posterior comparison failed")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--json", action='store_true')
    mode.add_argument("--pymc", action='store_true')
    args = cli.parse_args()
    params = _prepare(generate.generate(seed=2027))
    if args.json:
        print(json.dumps(params[0], separators=(',', ':'), allow_nan=False))
    else:
        _check(params)
        print("NumPy audit passed, including the 20% webinar cut.")
        if args.pymc:
            _pymc(params)
