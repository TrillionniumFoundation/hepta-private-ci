"""Check each physical clock decomposition independently from any SDK package."""
from unittest import TestCase
from random import Random
from .pricing import MODES, KINDS, bill, compare, read
from .pricing import price_regions, sensitivity


def predicted(batch, kind, mode):
    # Reconstruct second-pass opportunities without the policy or any raw requests.
    order = Random(732573+batch)
    drift = Random(296347+batch)
    changes = ([(4, 1, 3, 2, 0, 5)[batch]]*6 if kind == "common"
               else [drift.randrange(6) for _ in range(6)])
    right = wrong = 0
    for period in range(4):
        entries = order.sample(range(6), 6)
        if period not in (1, 3) or mode in ("G", "Z"):
            continue
        # Each entry is encountered once here. R has seen only its origin.
        prefix = []
        for entry in entries:
            shared = len(set(prefix)) == 1
            pair = len(prefix) >= 2 and prefix[-2] == prefix[-1]
            if mode == "P" and not shared:
                guess = None
            elif ((mode == "A" and pair) or (mode in "KP" and shared)
                  or (mode == "Q" and prefix)):
                guess = prefix[-1]
            else:
                guess = 0
            truth = changes[entry] if period == 3 else 0
            right += guess == truth
            wrong += guess is not None and guess != truth
            prefix.append(truth)
    return [right, wrong]


class Report(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.x = read()

    def test_execution(self):
        x = self.x
        self.assertEqual((x["sdk"], x["measured"], x["runners"], x["withdrawn"]),
                         ("0.30.0", 4032, 4038, 7))
        self.assertEqual(x["teacher"]["counts"]["accepted"], 6)
        total = 0
        for src, (schedule, first, last, arms, common) in x["panel"].items():
            kind, batch = src.split("_")
            self.assertCountEqual(schedule, MODES)
            self.assertEqual(len(arms), 14)
            opened, stopped, usage, traffic = common
            self.assertGreater(usage["cpu"], sum(a[5]["cpu"] for a in arms))
            self.assertTrue(opened["wall"] >= usage["launch"] and
                            stopped["wall"] >= usage["close_full"])
            self.assertEqual(traffic["arrived"], 3+sum(a[6]["arrived"] for a in arms))
            self.assertEqual(traffic["packets"], 2+sum(a[6]["packets"] for a in arms))
            self.assertGreater(min(first[:2]+last[:2]), 0)
            prior = {}
            for mode, item in zip(schedule+schedule[::-1], arms, strict=True):
                elapsed, frames, delivery, work, counts, costs, pipe, stats = item
                total += 1
                self.assertEqual(counts["claimed"], 24)
                self.assertEqual(counts["served"], 24)
                self.assertNotIn("arrivals", counts)
                self.assertEqual(pipe["arrived"], 51)
                self.assertEqual(pipe["packets"], 51+counts.get("tables", 0))
                self.assertGreater(pipe["sent"], 0)
                self.assertEqual(sum(d["count"] for d in stats.values()), 24)
                self.assertEqual(sum(d["post"] for d in stats.values()), counts.get("post_ack", 0))
                self.assertEqual(sum(d["function"] for d in stats.values()), elapsed[2])
                self.assertGreaterEqual(elapsed[0], costs["begin"]+costs["end"])
                n = work[0]+work[1]
                self.assertEqual(work[:2], predicted(int(batch), kind, mode))
                self.assertEqual(n, counts.get("tables", 0))
                if mode == "P":
                    self.assertTrue(6 <= n <= 10)
                else:
                    self.assertEqual(n, 0 if mode in "GZ" else 12)
                delivered = sum(stats.get(k, {}).get("count", 0) for k in
                                ("taken", "wrong", "busy", "late"))
                self.assertEqual(n, delivered)
                taken = stats.get("taken", {}).get("count", 0)
                self.assertEqual(24-taken, counts.get("direct", 0))
                self.assertLessEqual(taken, work[0])
                self.assertLessEqual(taken, counts.get("vectors", 0))
                self.assertLessEqual(counts.get("vectors", 0), n)
                self.assertLess(pipe["sent"], 24000)
                if mode == "G":
                    self.assertEqual(frames[0], 51)
                    self.assertFalse(delivery)
                else:
                    self.assertEqual(delivery[:5], [24, 24, 22, 0, 1])
                    self.assertEqual(frames[0], 53)
                    self.assertEqual(n+work[2]+work[4], 24)
                    self.assertEqual(prior.setdefault(mode, work[:3]), work[:3])
        self.assertEqual(total, 168)

    def test_clocks(self):
        for _, _, _, arms, _ in self.x["panel"].values():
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
                spec = t["vectors"]
                self.assertEqual(t["scans"], 144+spec-t["taken"])
                self.assertGreaterEqual(t["scans"], 144)
                for key, rec in compare(self.x, k, mode).items():
                    terms = sum(rec["batches"])
                    self.assertAlmostEqual(terms, rec["delta"], delta=.01)

    def test_controls(self):
        c = self.x["control"]
        self.assertEqual(c["match"]["vectors"], 1)
        self.assertNotIn("direct", c["match"])
        self.assertNotIn("tables", c["reuse"])
        self.assertEqual(c["off"]["denied"], 1)
        self.assertEqual(c["ordinary"][1]["direct"], 7)
        self.assertNotIn("taken", c["ordinary"][0])
        for case in ("reuse", "late", "withdraw"):
            for item in ("direct", "repeat", "claimed", "served"):
                self.assertEqual(c[case][item], 1)

        self.assertEqual(set(c["gates"]), set("KAP"))
        for code, result in c["gates"].items():
            self.assertEqual(result["status"], [True]*8+[False, False])
            self.assertEqual(result["counts"]["claimed"], 10)
            self.assertEqual(result["counts"]["served"], 10)
            self.assertEqual(result["counts"]["tables"], 2 if code == "P" else 3)
            self.assertGreaterEqual(result["cases"].get("invalid", 0)+result["cases"].get("busy", 0), 1)
            self.assertEqual(result["cases"]["missing"], 8 if code == "P" else 7)

    def test_regions(self):
        with self.assertRaises(ValueError):
            price_regions(self.x, value=-1)
        for price, fee in ((0, 0), (1, 0), (2, 0), (2, .001)):
            z = sensitivity(self.x, price, fee)
            for choices, settings in zip(
                    [z["pooled"], z["first"], z["reverse"], *z["omit"]],
                    [{}, dict(direction=0), dict(direction=1), *[dict(drop=i) for i in range(6)]],
                    strict=True):
                pairs = {mode: [bill(self.x, k, mode, **settings) for k in KINDS]
                         for mode in MODES}
                for p in (0, .2, .5, .75, 1, *(v for span in choices.values() for v in span)):
                    costs = {mode: sum(w*((t["cpu"]+price*t["receipt"])/1e6+fee*t["bytes"])
                                       for w, t in zip((p, 1-p), rows, strict=True))
                             for mode, rows in pairs.items()}
                    selected = [m for m, (lo, hi) in choices.items() if lo-1e-12 <= p <= hi+1e-12]
                    self.assertTrue(selected)
                    for m in selected:
                        self.assertAlmostEqual(costs[m], min(costs.values()), delta=1e-7)
