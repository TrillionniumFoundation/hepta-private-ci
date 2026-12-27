"""Audit all published arms and the two technical orders with the Python standard library."""
from unittest import TestCase
from .pricing import DELAYS, MODES, KINDS, bill, compare, read


class Report(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = [read(d) for d in DELAYS]

    def test_complete(self):
        for x in self.data:
            self.assertEqual((x["sdk"], x["measured"], x["runners"], x["withdrawn"]),
                             ("0.30.0", 4032, 4038, 7))
            self.assertEqual(x["teacher"]["counts"]["accepted"], 6)
            for schedule, first, last, arms in x["panel"].values():
                self.assertEqual(sorted(schedule), sorted(MODES))
                self.assertEqual(len(arms), 14)
                self.assertGreater(min(first[:2]+last[:2]), 0)

    def test_process(self):
        observed = 0
        for x in self.data:
            for schedule, _, _, arms in x["panel"].values():
                signature = {}
                for mode, item in zip(schedule+schedule[::-1], arms, strict=True):
                    elapsed, frames, delivery, work, counts, costs, pipe, details = item
                    observed += 1
                    self.assertEqual(counts["claimed"], 24)
                    self.assertEqual(counts["served"], 24)
                    self.assertGreaterEqual(elapsed[0], costs["launch"]+costs["open"])
                    self.assertGreater(costs["cpu"], 0)
                    self.assertGreaterEqual(costs["open"], costs["init"])
                    self.assertGreaterEqual(costs["init"], costs["source"])
                    self.assertEqual(pipe["arrived"], 52)
                    n = counts.get("tables", 0)
                    self.assertEqual(pipe["packets"], 51+n)
                    self.assertGreater(pipe["sent"], n*8164)
                    self.assertEqual(sum(d["count"] for d in details.values()), 24)
                    self.assertTrue(set(details) <= {"cached", "built", "wrong", "missing",
                                                     "late", "taken"})
                    for label, d in details.items():
                        times = [0, d["wake"], d["ready"], d["ack"], d["receipt"]]
                        self.assertEqual(times, sorted(times))
                        self.assertLessEqual(d["sent"], d["ack"])
                        if label == "late":
                            self.assertGreater(d["table"], 0)
                        else:
                            self.assertLessEqual(d["table"], 0)
                    if len(mode) == 1:
                        self.assertEqual(n, 0)
                        self.assertEqual(frames[0], 51)
                        self.assertFalse(delivery)
                        if mode == "G":
                            self.assertEqual(counts["direct"], 24)
                        elif mode == "U":
                            self.assertEqual(counts["warm"], 72)
                            self.assertEqual(details["cached"]["count"], 24)
                        else:
                            self.assertEqual(counts["lazy"], details["built"]["count"])
                    else:
                        self.assertEqual(delivery[:5], [24, 24, 22, 0, 1])
                        self.assertEqual(frames[0], 53 if mode[1] == "M" else 75)
                        self.assertEqual(work[0]+work[1], n)
                        self.assertEqual(n+work[2]+work[4], 24)
                        self.assertEqual(n, sum(details.get(k, {}).get("count", 0)
                                                for k in ("taken", "late", "wrong")))
                        self.assertEqual(signature.setdefault(mode[0], work[:3]), work[:3])
                        used = details.get("taken", {}).get("count", 0)
                        self.assertLessEqual(used, work[0])
                        self.assertEqual(24-used, counts.get("direct", 0))
        self.assertEqual(observed, 504)

    def test_bill(self):
        for x in self.data:
            for k in KINDS:
                for code in MODES:
                    cost = bill(x, k, code)
                    self.assertGreater(cost["cpu"], cost["host"]+cost["child"])
                    self.assertLessEqual(cost["ready"], cost["receipt"])
                    self.assertEqual(cost["pipe"]+cost["channel"], cost["bytes"])
                    if code[0] in "HQ":
                        self.assertEqual(cost["scans"], 144+cost["candidates"]-cost["taken"])
                    for name, rec in compare(x, k, code).items():
                        fixed = x["teacher"][name] if name in ("wall", "cpu") and code[0] == "H" else 0
                        self.assertAlmostEqual(sum(rec["batches"])+fixed, rec["delta"], delta=.01)

    def test_controls(self):
        for data in self.data:
            c = data["control"]
            self.assertLess(c["pause"][1], c["pause"][2])
            self.assertEqual(c["off"][0]["denied"], 1)
            self.assertEqual(c["ordinary"][0]["invalid"]["count"], 1)
            self.assertEqual(c["ordinary"][1]["direct"], 7)
            for name, expected in (("pause", "missing"), ("no_preview", "invalid"),
                                   ("withdraw", "invalid"), ("late", "late")):
                self.assertEqual(c[name][0], expected)
                for k in ("direct", "served", "repeat", "claimed"):
                    self.assertEqual(c[name][3][k], 1)
