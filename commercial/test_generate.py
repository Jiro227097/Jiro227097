"""Checks for the AM-01 data contract and its negative-control experiment."""
from collections import Counter, defaultdict
from random import Random
import unittest

if __package__:
    from . import generate as g
else:
    import generate as g


class PanelTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel = g.generate()

    def test_hierarchy_and_assignments(self):
        sites = self.panel["facilities"]
        people = {h["hcp_id"]: h["facility_id"] for h in self.panel["hcps"]}
        self.assertEqual(len(people), len(self.panel["hcps"]))
        self.assertEqual(len(people), 1440)
        self.assertEqual({s["facility_id"] for s in sites},
                         {f"F{i:04}" for i in range(1, 721)})
        self.assertEqual(Counter(s["region"] for s in sites), dict.fromkeys(g.REGIONS, 180))
        staff = Counter(people.values())
        areas, reps, kinds = defaultdict(set), defaultdict(set), defaultdict(Counter)
        for site in sites:
            area = site["territory"]
            self.assertEqual(staff[site["facility_id"]], 4 if site["kind"] == "hospital" else 1)
            areas[site["region"]].add(area)
            reps[area].add(site["rep"])
            kinds[area][site["kind"]] += 1
        self.assertEqual(len(reps), 12)
        self.assertTrue(all(len(a) == 3 for a in areas.values()))
        self.assertTrue(all(len(r) == 2 for r in reps.values()))
        self.assertTrue(all(c == {"hospital": 20, "clinic": 40} for c in kinds.values()))
        self.assertEqual(len({s["rep"] for s in sites}), 24)

    def test_contact_keys_and_follow_up_gaps(self):
        rows = self.panel["contacts"]
        people = {h["hcp_id"]: h["facility_id"] for h in self.panel["hcps"]}
        self.assertEqual(len({e["event_id"] for e in rows}), len(rows))
        events = {(e["facility_id"], e["week"]): e for e in rows}
        self.assertEqual(len(events), len(rows))
        gaps = set()
        for (site, week), e in events.items():
            self.assertEqual(people[e["hcp_id"]], site)
            self.assertTrue(1 <= week <= g.END)
            if e["kind"] == "followup":
                prior = events.get((site, week - 1)) or events[site, week - 2]
                self.assertEqual((prior["kind"], prior["hcp_id"]), ("webinar", e["hcp_id"]))
                gaps.add(week - prior["week"])
        self.assertEqual(gaps, {1, 2})

    def test_spend_panel_and_scale(self):
        rows = self.panel["marketing"]
        keys = {(r["region"], r["week"], r["channel"]) for r in rows}
        self.assertEqual(len(rows), len(keys))
        self.assertEqual(keys, {(r, w, c) for r in g.REGIONS
                                for w in range(1, 170) for c in g.CHANNELS})
        self.assertTrue(all(type(r["spend"]) is int and r["spend"] > 0 for r in rows))
        mean = sum(r["spend"] for r in rows) / (13 * 4)  # quarters x regions
        self.assertTrue(22_500_000 < mean < 27_500_000)

    def test_latest_visible_version_even_when_shuffled(self):
        first = dict(facility_id="F0001", week=154, as_of=155, quantity=8)
        update = dict(first, as_of=158, quantity=5)
        data = dict(self.panel, orders=[update, first])
        self.assertEqual(g.snapshot(data, 154)["orders"], [])
        frozen = g.snapshot(data)
        self.assertEqual(frozen["orders"], [first])
        self.assertEqual(g.snapshot(data, 158)["orders"], [update])
        self.assertNotIn("truth", frozen)
        for key in ("contacts", "marketing"):
            self.assertEqual(max(r["week"] for r in frozen[key]), 156)
        with self.assertRaises(ValueError):
            g.snapshot(data, 174)

    def test_closure_and_first_order_oracle(self):
        ledger = self.panel["orders"]
        self.assertEqual({r["as_of"] - r["week"] for r in ledger}, set(range(5)))
        self.assertEqual(len(ledger), len({(r["facility_id"], r["week"], r["as_of"])
                                           for r in ledger}))
        final = g.snapshot(self.panel, 173)["orders"]
        self.assertLess(len(final), len(ledger))
        self.assertEqual(len(final), len({(r["facility_id"], r["week"]) for r in final}))
        first = {}
        for r in final:
            fid = r["facility_id"]
            first[fid] = min(first.get(fid, 170), r["week"])
        for row in self.panel["truth"]:
            self.assertEqual(row["first_week"], first.get(row["facility_id"], 0))
        self.assertTrue(any(w > 156 for w in first.values()))
        self.assertGreater(720 - len(first), 100)

    def test_zero_effect_even_with_all_contacts_removed(self):
        # Under the null only, replacing every personal exposure with silence
        # leaves the *entire* ledger identical, not just the aggregate count.
        null = g.generate(world="null")
        self.assertEqual(null["contacts"], self.panel["contacts"])
        self.assertEqual(null["marketing"], self.panel["marketing"])
        self.assertNotEqual(null["truth"], self.panel["truth"])
        _, demand, _ = g._campaigns(Random("2027/campaign"))
        silent = []
        for site, oracle in zip(null["facilities"], null["truth"]):
            rng = Random(f"2027/{site['facility_id']}/sales")
            g._orders(rng, site, oracle["interest"], {}, demand, "null", silent)
        self.assertEqual(silent, null["orders"])
        with self.assertRaises(ValueError):
            g.generate(world="unknown")


if __name__ == "__main__":
    unittest.main()
