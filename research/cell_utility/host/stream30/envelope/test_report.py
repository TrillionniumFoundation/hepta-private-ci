"""Cross-check counts and prices without importing the SDK or the transport."""
from itertools import product
from pathlib import Path
from unittest import TestCase
import json

from .bills import MODES, bill, compare


class Delivery(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.x = json.loads(Path(__file__).with_name("results.json").read_text())

    def test_coverage(self):
        x = self.x
        self.assertEqual((x["measured"], x["runners"], x["same_history_members"]), (6912, 6918, 5184))
        self.assertEqual(x["sdk"], "0.30.0")
        self.assertEqual(set(x["panel"]), {f"{kind}_{delay}_{b}" for kind, delay, b in
                                         product(("common", "separate"), (0, 12), range(6))})
        for group in x["panel"].values():
            self.assertEqual(set(group), set(MODES))
            for method, data in group.items():
                times, frames, proof, work, alone, joined = data
                self.assertGreater(min(times), 0)
                self.assertGreater(times[0], times[2])
                self.assertGreater(times[2], times[3])
                good, wrong, empty, taken, early, unused, direct, reads, missed = work
                self.assertEqual((taken, unused, direct+taken, reads), (good, wrong, 24, 24+wrong))
                self.assertLessEqual(early, good)
                self.assertEqual(good+wrong+empty+missed, 0 if method in ("G", "I") else 24)
                if len(method) == 2:
                    self.assertEqual(proof[:5], [24, 24, joined[0], 0, 1])
                    self.assertEqual(24, alone[0]+joined[0])
                    self.assertEqual(frames[0], 75-joined[0])
                    self.assertGreater(proof[5], proof[6])
                    self.assertGreater(proof[6], 0)
                    self.assertLessEqual(joined[0], 22 if method[1] == "M" else 0)
                else:
                    self.assertEqual(proof, [0]*8)
                    self.assertEqual(frames[0], 0 if method == "I" else 51)

    def test_equivalence(self):
        for group in self.x["panel"].values():
            for model in "HQR":
                vectors = [group[model+p][3] for p in "SAM"]
                # Physical readiness can change even if every prediction and action is equal.
                logical = [tuple(v[:4]+v[5:]) for v in vectors]
                self.assertEqual(logical, [logical[0]]*3)
        for lag in (12, 0):
            for m, expected in {"H": (139, 5, 0), "Q": (67, 5, 72), "R": (42, 30, 72)}.items():
                for p in "SAM":
                    self.assertEqual(tuple(bill(self.x, "common", lag, m+p)[3][:3]), expected)

    def test_accounting(self):
        x = self.x
        for k, lag in product(("common", "separate"), (12, 0)):
            for mode in MODES:
                price, packets, *_ = bill(x, k, lag, mode)
                arms = [x["panel"][f"{k}_{lag}_{i}"][mode] for i in range(6)]
                prior = mode[0] in "VH"
                catalog = sum(x["stages"][f"tools_{i}"]["wall"] for i in range(6))
                expected = sum(row[0][0] for row in arms)+catalog+(x["teacher"]["wall"] if prior else 0)
                self.assertEqual(price[0], expected)
                self.assertEqual(packets[0], sum(row[1][0] for row in arms)+14*int(prior))
            for m in "HQR":
                c = compare(x, k, lag, m+"M", m+"S")
                for j, key in enumerate(("wall", "cpu", "service")):
                    d = [x["panel"][f"{k}_{lag}_{i}"] for i in range(6)]
                    diffs = [a[m+"M"][0][j]-a[m+"S"][0][j] for a in d]
                    self.assertEqual(c[key]["delta_ns"], sum(diffs))
                    self.assertEqual(c[key]["drop_one_ns"], [sum(diffs)-v for v in diffs])

    def test_cancellations(self):
        self.assertEqual(self.x["withdrawn"], 7)
        for method, arm in self.x["control"].items():
            canceled = int(method == "M")
            self.assertEqual(arm["delivery"][:2], [5-canceled, 2-canceled])
            self.assertEqual(arm["delivery"][3], canceled)
            for k, n in dict(accepted=5, replayed=1, omitted=3, direct=2, invalidated=1,
                             cleared=2, removed=1, unused=2).items():
                self.assertEqual(arm["counts"][k], n)
