"""Checks for the quarterly spend analysis. No external model or network."""

import json
import unittest
import numpy as np

if __package__:
    from . import generate as g, mix
else:
    import generate as g
    import mix


class TestMix(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = g.generate()
        cls.result = mix.analyze(cls.data)

    def test_endpoints_budget_and_units(self):
        json.dumps(self.result, allow_nan=False)
        plans = self.result["plans"]
        self.assertEqual(len(plans), 11)
        self.assertEqual(plans[0]["spend"], [30, 25, 20, 5, 20])
        self.assertEqual(plans[-1]["spend"], [40, 20, 15, 5, 20])
        self.assertEqual([plans[0][k] for k in ("delta", "lo", "hi")], [0, 0, 0])
        for i, p in enumerate(plans):
            self.assertEqual(p["step"], i)
            self.assertEqual(sum(p["spend"]), 100)
            self.assertLessEqual(p["lo"], p["delta"])
            self.assertLessEqual(p["delta"], p["hi"])

    def test_carryover_sensitivity_reuses_the_reference(self):
        runs = self.result["sensitivity"]
        self.assertEqual([r["decay"] for r in runs], [0.25, 0.5, 0.75])
        self.assertEqual(runs[1]["mae"], self.result["mae"])
        self.assertEqual(runs[1]["plans"], [
            {key: p[key] for key in ("step", "delta", "lo", "hi")}
            for p in self.result["plans"]])
        for run, error, contrast in zip(runs, [124.27, 118.34, 134.07], [-934, -1376, -1806]):
            self.assertAlmostEqual(run["mae"], error, delta=0.01)
            self.assertAlmostEqual(run["plans"][5]["delta"], contrast, delta=0.5)
            self.assertEqual(len(run["plans"]), 11)
            for i, p in enumerate(run["plans"]):
                self.assertEqual(p["step"], i)
                self.assertLessEqual(p["lo"], p["delta"])
                self.assertLessEqual(p["delta"], p["hi"])

    def test_each_decay_refits_and_carries_history_across_the_cutoff(self):
        for run in self.result["sensitivity"]:
            with self.subTest(decay=run["decay"]):
                self.check_contrast(run)

    def check_contrast(self, run):
        # Recount the end-to-end contrast independently. Use a triangular
        # lag matrix instead of recursion and solve an augmented least squares
        # problem instead of normal equations. This also checks yen conversion.
        spend, orders = mix._panel(self.data)
        lag = np.arange(169)
        weights = np.tril(run["decay"] ** (lag[:, None] - lag[None, :]))
        half = 2 * spend[52:152].mean(axis=(0, 1))

        def exposure(plan):
            quarter = np.broadcast_to(np.array(plan) * 1e6 / 52, (13, 4, 5))
            stock = np.einsum("ij,jrc->irc", weights, np.vstack((spend, quarter)))
            return stock / (stock + half)

        base = exposure([30, 25, 20, 5, 20])
        actual = exposure([40, 20, 15, 5, 20])
        train = base[52:152].reshape(-1, 5)
        sd = train.std(axis=0)
        z = (train - train.mean(axis=0)) / sd
        t = np.repeat(np.arange(53, 153), 4) / 52
        x = np.column_stack((np.tile(np.eye(4), (100, 1)), t,
                             np.sin(2*np.pi*t), np.cos(2*np.pi*t), z))
        augmented = np.vstack((x, np.pad(np.eye(5), ((0, 0), (7, 0)))))
        target = np.r_[orders[52:152].ravel(), np.zeros(5)]
        beta = np.linalg.lstsq(augmented, target, rcond=None)[0][-5:]
        independent = ((actual[156:] - base[156:]) @ (beta / sd)).sum()
        self.assertAlmostEqual(run["plans"][-1]["delta"], independent, delta=0.005)

    def test_pairing_preserved_for_duplicate_scenarios(self):
        spend, orders = mix._panel(self.data)
        weekly = mix.PLANS[[0, 5, 0, 5], None, :] * 1e6 / 52
        for decay in mix.DECAYS:
            run = mix._fit_decay(spend, orders, weekly, decay)
            for key in ("delta", "lo", "hi"):
                a, b, c, d = [p[key] for p in run["plans"]]
                self.assertEqual((a, c), (0, 0))
                self.assertEqual(b, d)

    def test_no_unclosed_labels_future_spend_or_oracle(self):
        # Even orders already visible from W153 on are not closed at W156.
        clean = g.snapshot(self.data, 156)
        clean["orders"] = [r for r in clean["orders"] if r["week"] <= 152]
        self.assertEqual(mix.analyze(clean), self.result)

    def test_spend_required_exactly_once(self):
        spend = self.data["marketing"]
        for broken in (spend[1:], spend + [spend[0]], [dict(spend[0], spend=-1)] + spend[1:]):
            with self.assertRaises(ValueError):
                mix.analyze(dict(self.data, marketing=broken))

    def test_late_revision_rejected(self):
        late = dict(self.data["orders"][0], week=90, as_of=95)
        with self.assertRaisesRegex(ValueError, "closure"):
            mix.analyze(dict(self.data, orders=[late]))

    def test_carry_in_and_decay(self):
        seq = np.array([4., 2., 0., 0.])
        full = mix._adstock(seq)
        np.testing.assert_equal(full, [4., 4., 2., 1.])
        np.testing.assert_equal(mix._adstock(seq[2:], full[1]), full[2:])

    def test_backtest_cutoffs_error_and_no_future_peeking(self):
        folds = self.result["folds"]
        self.assertEqual([f["test_end"] for f in folds], [126, 139, 152])
        for f in folds:
            self.assertEqual(f["as_of"], f["train_end"] + 4)
            self.assertEqual(f["test_start"], f["as_of"] + 1)
            self.assertEqual(f["test_end"] - f["test_start"], 12)
        for field in ("mae", "baseline_mae"):
            avg = sum(f[field] for f in folds) / 3
            self.assertAlmostEqual(self.result[field], avg, delta=0.001)
        # Extreme later spend must not leak into scaling or first-fold adstock.
        spend, orders = mix._panel(self.data)
        later = spend.copy()
        later[126:] *= 3
        weekly = mix.PLANS[:, None, :] * 1e6 / 52
        for decay in mix.DECAYS:
            before = mix._fit_decay(spend, orders, weekly, decay)["folds"]
            changed = mix._fit_decay(later, orders, weekly, decay)["folds"]
            self.assertEqual(changed[0], before[0])
            self.assertNotEqual(changed[1], before[1])

    def test_support_catches_univariate_and_joint_extrapolation(self):
        spend, _ = mix._panel(self.data)
        query = np.stack((spend[:13].mean(axis=0), spend.max(axis=0) * 10))
        distances, limit, flags = mix._support(spend, query)
        self.assertEqual(distances[0], 0)
        self.assertGreater(distances[1], limit)
        self.assertEqual(flags[0], [])
        self.assertEqual(len(flags[1]), 20)
        for p in self.result["plans"]:
            within = p["distance"] <= self.result["support_limit"]
            self.assertEqual(p["supported"], within and not p["outside"])

    def test_posterior_against_small_analytic_example(self):
        # The centered predictor has sum of squares 8. Its ridge estimate
        # shrinks by 8/9. Integrating variance gives the stated t covariance.
        x = np.column_stack((np.ones(8), [1., -1.] * 4))
        y = np.array([4., 2.] * 4)
        fit = mix._regression(x, y, media=1)
        mean, precision, rss, df = fit
        np.testing.assert_allclose(mean, [3., 8 / 9])
        self.assertAlmostEqual(rss, 8 / 9)
        self.assertEqual(df, 7)
        draws = mix._draws(fit)
        expected = rss / (df - 2) * np.linalg.inv(precision)
        np.testing.assert_allclose(np.cov(draws), expected, atol=0.0015)


if __name__ == "__main__":
    unittest.main()
