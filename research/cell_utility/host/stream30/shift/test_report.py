"""Independent cost, combinatorial, coverage and state checks. No SDK dependency."""
from math import comb
from pathlib import Path
from unittest import TestCase
import json

from .bills import totals, pairs


class Evidence(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.x = json.loads(Path(__file__).with_name("results.json").read_text())

    def test_product_law(self):
        combos = self.x["proof"]["separate"]
        self.assertEqual(combos["cases"], 6**6)
        for name, item in combos["counts"].items():
            if name == "S":
                expected = [[k, 1, 5-k, 7, 5*6**(5-k)] for k in range(6)] + [[6, 0, 0, 6, 1]]
            else:
                expected = [[k, 6-k, 0, 12-k, comb(6, k)*5**(6-k)] for k in range(7)]
            self.assertEqual(item["histogram"], expected)
            self.assertEqual(item["sum"], [sum(row[i]*row[-1] for row in expected) for i in range(4)])

    def test_work_and_frames(self):
        x = self.x
        self.assertEqual((x["sdk"], x["measured"], x["runners"]), ("0.30.0", 4032, 4038))
        self.assertEqual(len(x["panel"]), 24)
        for k, group in x["panel"].items():
            self.assertEqual(set(group), set("GIVRQHS"))
            for m, (elapsed, traffic, confirmation, work) in group.items():
                right, wrong, empty, made, taken, early, unused, direct, scans, size, admitted, late = work
                self.assertGreater(min(elapsed), 0)
                self.assertGreater(elapsed[0], elapsed[2])
                self.assertGreater(elapsed[2], elapsed[3])
                self.assertEqual(taken+direct, 24)
                self.assertEqual((made, taken, unused), (right+wrong, right, wrong))
                self.assertEqual(scans, 24+wrong)
                self.assertEqual(size, scans*(8*1048576+8))
                self.assertLessEqual(early, taken)
                self.assertEqual(right+wrong+empty+late, 0 if m in "GI" else 24)
                self.assertEqual(admitted, 24 if m in "RQHS" else 0)
                self.assertEqual(confirmation[0], admitted)
                self.assertEqual(traffic[0], 0 if m == "I" else 51+admitted)
                if m == "I":
                    self.assertEqual(traffic, [0]*4)

    def test_composition(self):
        x = self.x
        for delay in (0, 12):
            for m in "VRQHS":
                _, traffic, _, work = totals(x, "common", delay, m)
                post = x["proof"]["common"]["counts"][m]["sum"]
                pre, missing = (108, 0) if m in "VHS" else (36, 72)
                self.assertEqual(work[:3], [pre+post[0], post[1], missing+post[2]])
                self.assertEqual(work[8], 108+post[3])
                self.assertEqual(traffic[0], 306+(14 if m in "VHS" else 0)+(144 if m != "V" else 0))
            for kind in ("common", "separate"):
                for method in "GIVRQHS":
                    a = totals(x, kind, delay, method)
                    b = totals(x, kind, delay, method, per_batch=True)
                    self.assertEqual(b[0][0]-a[0][0], 5*x["teacher"]["wall"] if method in "VHS" else 0)
                diff = pairs(x, kind, delay, "H", "Q")
                for j, key in enumerate(("wall", "cpu")):
                    bills = [x["panel"][f"{kind}_{delay}_{i}"] for i in range(6)]
                    self.assertEqual(diff[key]["delta_ns"], x["teacher"][key]+sum(
                        item["H"][0][j]-item["Q"][0][j] for item in bills))

    def test_control(self):
        x = self.x
        self.assertEqual(x["withdrawn"], 7)
        c = x["control"]["counts"]
        for k, expected in dict(confirmed=1, accepted=4, omitted=3, repeat=4,
                                forgotten=1, replayed=1, stopped=1, invalidated=1).items():
            self.assertEqual(c[k], expected)
