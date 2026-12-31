"""Independent ledger fixtures and a lifted-state check for sequence.py."""
import json
import math
import unittest

import numpy as np

if __package__:
    from . import generate, sequence as seq
else:
    import generate
    import sequence as seq


def panel(n=1):
    return dict(facilities=[dict(facility_id=i) for i in range(n)],
                contacts=[], orders=[], hcps=[], marketing=[])


def order(w, lag=0, site=0, quantity=1):
    return dict(facility_id=site, week=w, as_of=w+lag, quantity=quantity)


def event(w, kind, site=0):
    return dict(facility_id=site, week=w, kind=kind)


class WeeklyModelTest(unittest.TestCase):
    def test_order_preempts_contact_and_stays_absorbed(self):
        x = panel()
        x['contacts'] = [event(1, 'visit'), event(2, 'webinar'), event(4, 'followup'),
                         event(5, 'visit'), event(6, 'webinar')]
        x['orders'] = [order(4), order(4, 4, quantity=0), order(5, 4), order(6)]
        raw = seq._panel(x, 7)
        self.assertEqual(raw.tolist(), [[1, 2, 0, 3, 4, 4, 4]])
        self.assertEqual(list(zip(*seq._events(raw, 3))),
                         [(1, 2, 0), (2, 0, 3), (0, 3, 4)])
        x['orders'].reverse()
        np.testing.assert_array_equal(seq._panel(x, 7), raw)

    def test_lag_gap_train_and_holdout_boundaries(self):
        x = panel(6)
        x['orders'] = [order(w, lag=4, site=i)
                       for i, w in enumerate([109, 110, 113, 114, 152, 153])]
        r = seq.analyze(x)
        # All six eligible at W108. Three still eligible at W113.
        self.assertEqual(r['train_n'], 6 * 107)
        self.assertEqual(r['counts'][0], [6*107-1, 0, 0, 0, 1])
        self.assertEqual(r['test_n'], 1+39+39)
        self.assertEqual((r['brier13']['n'], r['brier13']['observed']), (7, 2))
        x['contacts'].append(event(152, 'visit', 5))
        x['orders'].append(order(130, site=5))
        changed = seq.analyze(x)
        self.assertNotEqual(changed['test_n'], r['test_n'])
        for k in ('counts', 'pairs', 'order13', 'matrix'):
            self.assertEqual(changed[k], r[k])

    def test_scores_independent_of_future_and_hidden_variables(self):
        x = panel()
        r = seq.analyze(x)
        x['truth'] = [dict(facility_id=0, first_week=100, interest=1)]
        x['contacts'] = [event(153, 'visit'), event(156, 'webinar')]
        x['orders'] = [order(153), order(157)]
        self.assertEqual(seq.analyze(x), r)

    def test_sparse_rows_smoothing_and_independent_loss(self):
        r = seq.analyze(panel())
        p = (107 + .5) / (107 + 2.5)
        self.assertAlmostEqual(r['loss']['base'], -math.log(p))
        self.assertAlmostEqual(r['loss']['first'], -math.log(p))
        self.assertAlmostEqual(r['loss']['second'], -math.log((107+10*p)/117))
        self.assertAlmostEqual(r['brier13']['base'], (1-(1-.5/109.5)**13)**2)
        for pair in r['pairs']:
            if not pair['n']:
                self.assertEqual(pair['p'], r['matrix'][seq.STATES.index(pair['key'][1])])
        self.assertEqual(r['matrix'][-1], [0, 0, 0, 0, 1])
        self.assertEqual(r['order13'][-1], 1)
        self.assertEqual(r['n'][-1], 0)

    def test_pair_recursion_against_explicit_17_state_matrix(self):
        x = panel(2)
        x['contacts'] = [event(1, 'visit'), event(2, 'webinar'), event(3, 'followup')]
        x['orders'] = [order(4)]
        _, p0, p1, p2 = seq._fit(seq._panel(x, 9))
        transition = np.zeros((17, 17))
        for i in range(16):
            a, b = divmod(i, 4)
            transition[i, 4*b:4*b+4] = p2[a, b, :4]
            transition[i, 16] = p2[a, b, 4]
        transition[16, 16] = 1
        for h in (1, 2, 13):
            _, single, pair = seq._horizons(p0, p1, p2, h)
            np.testing.assert_allclose(pair.ravel(), np.linalg.matrix_power(transition,h)[:16,16])
            np.testing.assert_allclose(single[:4], 1-np.linalg.matrix_power(p1[:4,:4],h).sum(1))

    def test_reject_ambiguous_records_and_empty_risk_sets(self):
        for orders, contacts in [([order(10, lag=5)], []), ([order(2)], []),
                                 ([order(113)], []), ([], [event(2,'visit'), event(2,'webinar')])]:
            with self.subTest(orders=orders, contacts=contacts), self.assertRaises(ValueError):
                seq.analyze(dict(panel(), orders=orders, contacts=contacts))

    def test_generated_ledger_reconciles_without_counting_repeats(self):
        x = generate.generate()
        r = seq.analyze(x)
        json.dumps(r, allow_nan=False)
        counts = np.asarray(r['counts'])
        np.testing.assert_array_equal(counts.sum(1), r['n'])
        np.testing.assert_array_equal(np.array([p['counts'] for p in r['pairs']])
                                      .reshape(4,4,5).sum(0), counts[:4])
        for row in r['matrix'] + [p['p'] for p in r['pairs']]:
            self.assertAlmostEqual(sum(row), 1.0)
            self.assertTrue(all(0 <= v <= 1 for v in row))
        # Only this test consults the simulator oracle.
        first = [t['first_week'] or 170 for t in x['truth']]
        self.assertEqual(int(counts[:,4].sum()), sum(3 <= w <= 109 for w in first))
        self.assertEqual(r['test_n'], sum(max(0,min(152,w)-113) for w in first))
        self.assertEqual(r['brier13']['observed'], sum(114 <= w <= 152 for w in first))


if __name__ == '__main__':
    unittest.main()
