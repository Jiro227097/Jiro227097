"""Checks for the AM-01 data contract and its negative-control experiment."""
from collections import Counter, defaultdict
from random import Random
import unittest

if __package__:
    from . import generate as g
    from .report import coverage
else:
    import generate as g
    from report import coverage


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

    def test_coverage_partitions_and_unique_reach(self):
        study = coverage(self.panel)
        self.assertEqual((study["start"], study["end"]), (144, 156))
        rows = study["rows"]
        self.assertEqual([(r["region"], r["kind"]) for r in rows],
                         [(r, k) for r in g.REGIONS for k in ("hospital", "clinic")])
        self.assertEqual(study, coverage(g.snapshot(self.panel, 156)))
        for group, bins, reached in [("all", [144, 158, 121, 297], 657),
                                     ("eligible", [77, 72, 49, 50], 212)]:
            for r in rows:
                s = r[group]
                self.assertEqual(s["n"], sum(s["visits"]))
                self.assertLessEqual(s["reachable"], s["n"])
                self.assertGreaterEqual(s["reachable"], s["n"] - s["visits"][0])
            self.assertEqual([sum(r[group]["visits"][i] for r in rows) for i in range(4)], bins)
            self.assertEqual(sum(r[group]["reachable"] for r in rows), reached)

    def test_coverage_clocks_and_activity_types(self):
        sites = [dict(facility_id=f, region="R1", kind="hospital") for f in "ABCDE"]
        contacts = [dict(facility_id=f, week=w, kind=k) for f, w, k in [
            ("A", 143, "visit"), ("A", 157, "visit"), ("B", 144, "webinar"),
            ("B", 145, "followup"), ("C", 156, "visit"), ("D", 144, "visit"),
            ("D", 155, "visit"), *(("E", w, "visit") for w in range(144, 148))
        ]]
        panel = dict(self.panel, facilities=sites, contacts=contacts, orders=[
            dict(facility_id="A", week=156, as_of=157, quantity=7),
            dict(facility_id="B", week=153, as_of=156, quantity=0),
            dict(facility_id="C", week=4, as_of=5, quantity=5)])
        row = coverage(panel)["rows"][0]
        self.assertEqual(row["all"], dict(n=5, visits=[2, 1, 1, 1], reachable=4))
        self.assertEqual(row["eligible"], dict(n=4, visits=[2, 0, 1, 1], reachable=3))
        with self.assertRaises(ValueError):
            coverage(dict(panel, facilities=sites + sites[:1]))
        with self.assertRaises(ValueError):
            coverage(dict(panel, facilities=sites[:-1]))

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
