"""Boundary and accounting checks for the synthetic commercial panel."""
import json
import unittest

if __package__:
    from . import field
else:
    import field


def event(week, kind, hcp="A", site="F1"):
    return {"facility_id": site, "hcp_id": hcp, "kind": kind, "minutes": 20,
            "week": week, "event_id": f"{site}-{hcp}-{week}-{kind}"}


def order(site, week, seen=None, qty=10):
    return {"facility_id": site, "week": week,
            "as_of": week if seen is None else seen, "quantity": qty}


def fixture(n=5):
    return {"facilities": [{"facility_id": f"F{i}"} for i in range(1, n + 1)],
            "contacts": [], "orders": [], "hcps": [], "marketing": [], "truth": []}


class FieldTest(unittest.TestCase):
    def test_boundaries_and_distinct_contact(self):
        # Decision W22, visits W10-22, webinar anchors W12-20.
        exposure = field._exposures
        events = [event(9, "visit"), event(10, "visit"), event(12, "webinar"),
                  event(14, "followup", "B"), event(22, "visit"), event(23, "visit")]
        self.assertEqual(exposure(events, 22), ("2", "VW"))
        self.assertEqual(exposure(events + [event(14, "followup")], 22), ("2", "VWF"))
        self.assertEqual(exposure([event(11, "webinar"), event(21, "webinar")], 22),
                         ("0", "other"))
        self.assertEqual(exposure([event(17, "visit"), event(20, "webinar"),
                                   event(22, "followup")], 22), ("1", "WF"))
        self.assertEqual(exposure([event(t, "visit") for t in range(10, 23)], 22),
                         ("4+", "other"))

    def test_earliest_anchor_no_cherry_picking(self):
        events = [event(12, "webinar"), event(16, "visit"),
                  event(17, "webinar"), event(18, "followup")]
        self.assertEqual(field._exposures(events[::-1], 22), ("1", "W"))

    def test_vintage_cancellation_and_denominator(self):
        data = fixture()
        data["orders"] = [
            order("F1", 22),                                 # already ordered
            order("F2", 22, 24), order("F2", 25),           # late, stays eligible
            order("F3", 23), order("F3", 23, 27, qty=0),   # cancellation
            order("F4", 35, 39), order("F5", 36),          # boundary and outside
        ]
        result = field._summarize(data, (22,))
        self.assertEqual((result["n"], result["late"], result["first"]), (4, 1, 1))
        self.assertEqual(result["dose"][0]["rate"], 0.25)
        self.assertIsNone(result["dose"][1]["rate"])
        self.assertIsNone(result["paths"][0]["lo"])
        # Earlier features are unaffected by post-decision contacts or hidden interest.
        data["truth"] = [{"facility_id": "F3", "interest": 9.0, "first_week": 25}]
        data["contacts"] = [event(23, "visit", site="F4")]
        self.assertEqual(result, field._summarize(data, (22,)))

    def test_states_and_cohort_accounting(self):
        data = fixture()
        for i, path in enumerate(["VWF", "VW", "WF", "W"], start=1):
            for j, (letter, kind) in enumerate(zip("VWF", ("visit", "webinar", "followup"))):
                if letter in path:
                    data["contacts"].append(event(14 + j, kind, site=f"F{i}"))
        data["orders"] = [order("F1", 23), order("F1", 24), order("F4", 35)]
        result = field._summarize(data, (22,))
        self.assertEqual([r["n"] for r in result["paths"]], [1, 1, 1, 1, 1])
        self.assertEqual([r["first"] for r in result["paths"]], [1, 0, 0, 1, 0])
        self.assertEqual([(r["to"], r["n"]) for r in result["transitions"]],
                         [(4, 5), (2, 4), (1, 2), (1, 2)])
        self.assertEqual([r["first"] for r in result["dose"]], [1, 1, 0, 0, 0])

    def test_cluster_repetition_and_holdout_isolation(self):
        data = fixture(2)
        data["orders"] = [order("F1", 152, 156)]
        out = field.analyze(data, data)
        data["orders"].append(order("F2", 157))
        data["contacts"].append(event(157, "webinar", site="F2"))
        self.assertEqual(out, field.analyze(data, data))
        self.assertEqual(out["cuts"], list(range(22, 140, 13)))
        self.assertEqual(out["close"], 156)
        row = out["main"]["dose"][0]
        self.assertEqual((row["k"], row["n"], row["first"]), (2, 20, 1))
        # A resample of two facilities includes 0, 1, or 2 copies of F1.
        self.assertEqual((row["lo"], row["hi"]), (0, 0.1))
        json.dumps(out, allow_nan=False)

    def test_direct_contrast_uses_matched_resamples(self):
        # The same facilities contribute to both contrasts: F1..F3 to 3/VWF
        # and F4..F6 to 2/VW. The unrounded contrasts and intervals must agree.
        data = fixture(6)
        for i in range(1, 7):
            site = f"F{i}"
            for week in ([10, 12, 14] if i <= 3 else [12, 14]):
                data["contacts"].append(event(week, "visit", site=site))
            data["contacts"].append(event(15, "webinar", site=site))
            if i <= 3:
                data["contacts"].append(event(16, "followup", site=site))
        data["orders"] = [order(site, 24) for site in ("F1", "F2", "F4")]
        contrasts = field._summarize(data, (22,))["contrasts"]
        self.assertEqual(contrasts["third"], contrasts["follow"])
        self.assertAlmostEqual(contrasts["third"]["diff"], 1/3, places=6)
        self.assertLess(contrasts["third"]["lo"], 0)
        self.assertGreater(contrasts["third"]["hi"], 0)

    def test_empty_eligible_roster(self):
        data = fixture(1)
        data["orders"] = [order("F1", 1)]
        out = field._summarize(data)
        self.assertEqual((out["n"], out["facilities"]), (0, 0))
        self.assertIsNone(out["contrasts"]["third"]["diff"])
        for key in ("dose", "paths", "transitions"):
            for row in out[key]:
                self.assertIsNone(row["rate"])
                self.assertIsNone(row["lo"])
                self.assertIsNone(row["hi"])


if __name__ == "__main__":
    unittest.main()
