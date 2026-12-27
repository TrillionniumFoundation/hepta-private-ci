"""Check each physical clock decomposition independently from any SDK package."""
from unittest import TestCase
from .pricing import MODES, KINDS, bill, compare, read


class Report(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.x = read()

    def test_execution(self):
        x = self.x
        self.assertEqual((x["sdk"], x["measured"], x["runners"], x["withdrawn"]),
                         ("0.30.0", 5184, 5190, 7))
        self.assertEqual(x["teacher"]["counts"]["accepted"], 6)
        total = 0
        for schedule, first, last, arms in x["panel"].values():
            self.assertCountEqual(schedule, MODES)
            self.assertEqual(len(arms), 18)
            self.assertGreater(min(first[:2]+last[:2]), 0)
            prior = {}
            for mode, item in zip(schedule+schedule[::-1], arms, strict=True):
                elapsed, frames, delivery, work, counts, costs, pipe, stats = item
                total += 1
                self.assertEqual(counts["claimed"], 24)
                self.assertEqual(counts["served"], 24)
                self.assertNotIn("arrivals", counts)
                self.assertEqual(pipe["arrived"], 52)
                self.assertEqual(pipe["packets"], 51+counts.get("tables", 0))
                self.assertGreater(pipe["sent"], counts.get("tables", 0)*8164)
                self.assertEqual(sum(d["count"] for d in stats.values()), 24)
                self.assertEqual(sum(d["post"] for d in stats.values()), counts.get("post_ack", 0))
                self.assertEqual(sum(d["function"] for d in stats.values()), elapsed[2])
                self.assertGreaterEqual(elapsed[0], costs["launch"]+costs["open"])
                if mode.endswith("S"):
                    self.assertNotIn("post_ack", counts)
                    self.assertNotIn("during_wait", counts)
                if mode[0] in "HQ":
                    self.assertEqual(delivery[:5], [24, 24, 22, 0, 1])
                    self.assertEqual(frames[0], 53 if mode[0] == "Q" else 75)
                    n = counts["tables"]
                    self.assertEqual(work[0]+work[1], n)
                    self.assertEqual(n+work[2]+work[4], 24)
                    self.assertEqual(n, sum(stats.get(k, {}).get("count", 0)
                                            for k in ("taken", "late", "wrong")))
                    self.assertEqual(prior.setdefault(mode[0], work[:3]), work[:3])
                    used = stats.get("taken", {}).get("count", 0)
                    self.assertLessEqual(used, work[0])
                    self.assertEqual(24-used, counts.get("direct", 0))
                else:
                    self.assertEqual(frames[0], 51)
                    self.assertFalse(delivery)
                    if mode[0] == "G":
                        self.assertEqual(counts["direct"], 24)
                    else:
                        self.assertEqual(counts["warm"], 72)
                        self.assertEqual(stats["cached"]["count"], 24)
        self.assertEqual(total, 216)

    def test_clocks(self):
        for _, _, _, arms in self.x["panel"].values():
            for entry in arms:
                for name, d in entry[7].items():
                    a = [0, d["wake"], d["ready"], d["receipt"], d["after"]]
                    self.assertEqual(a, sorted(a))
                    self.assertEqual(d["start"]+d["dispatch"]+d["transport"], d["receipt"])
                    self.assertEqual(d["dispatch"]+d["transport"]+d["resume"], d["function"])
                    self.assertEqual(d["start"]+d["function"]+d["tail"]+d["drain"], d["after"])
                    self.assertGreaterEqual(min(d[v] for v in ("tail", "drain", "dispatch", "resume")), 0)
                    if name == "late":
                        self.assertGreater(d["arrival"], 0)
                    else:
                        self.assertLessEqual(d["arrival"], 0)
                        self.assertEqual(d["post"], 0)

    def test_bill(self):
        for k in KINDS:
            for mode in MODES:
                t = bill(self.x, k, mode)
                self.assertEqual(t["channel"]+t["pipe"], t["bytes"])
                self.assertGreater(t["cpu"], t["host"]+t["child"])
                if mode[0] in "HQ":
                    self.assertEqual(t["scans"], 144+t["candidates"]-t["taken"])
                for key, rec in compare(self.x, k, mode).items():
                    terms = sum(rec["batches"])
                    if key in ("wall", "cpu") and mode[0] == "H":
                        terms += self.x["teacher"][key]
                    self.assertAlmostEqual(terms, rec["delta"], delta=.01)

    def test_block(self):
        control = self.x["control"]
        self.assertEqual(control["blocked"][0]["late"]["post"], 1)
        self.assertEqual(control["blocked"][1]["claimed"], 1)
        self.assertEqual(control["off"]["denied"], 1)
        for case in ("withdraw", "no_preview"):
            for item in ("direct", "repeat", "claimed", "served"):
                self.assertEqual(control[case][item], 1)
