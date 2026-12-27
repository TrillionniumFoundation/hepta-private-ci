"""Invariants and charge checks without importing the SDK or any of the service classes."""
from unittest import TestCase
from .pricing import read, bill, compare, paths


class Results(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read()

    def test_size(self):
        x = self.data
        self.assertEqual((x["sdk"], x["runners"], x["measured"], x["withdrawn"]),
                         ("0.30.0", 16134, 16128, 7))
        self.assertEqual(len(x["panel"]), 24)
        count = 0
        for group, (order, head, tail, arms) in x["panel"].items():
            self.assertEqual(sorted(order), sorted(paths(group.split("_")[0])))
            self.assertEqual(len(arms), 2*len(order))
            self.assertGreater(min(head[:2]+tail[:2]), 0)
            count += len(arms)*24
        self.assertEqual(count, x["measured"])

    def test_readiness(self):
        for order, _, _, trials in self.data["panel"].values():
            logical = {}
            for mode, arm in zip(order+order[::-1], trials, strict=True):
                t, frames, receipt, work, signals, clocks = arm
                self.assertGreater(t[0], t[2])
                self.assertGreater(t[2], t[3])
                right, wrong, empty, early, scans, prepared, unused, lost = work
                registers, flags, skipped_right, skipped_wrong, raw_wrong = signals
                self.assertEqual(prepared, right+wrong)
                self.assertEqual(unused, wrong)
                self.assertEqual(scans, 24+wrong)
                self.assertEqual(wrong+skipped_wrong, raw_wrong)
                self.assertLessEqual(early, right)
                if len(mode) == 1:
                    self.assertEqual(frames[0], 0 if mode == "I" else 51)
                    self.assertEqual(signals, [0]*5)
                    self.assertFalse(receipt or clocks)
                    continue
                self.assertEqual(right+wrong+empty+lost, 24)
                self.assertEqual(receipt[:2], [24, 24])
                self.assertEqual(receipt[3:5], [0, 1])
                self.assertEqual(flags, 24 if mode.endswith("+") else 0)
                self.assertLessEqual(skipped_right+skipped_wrong, flags)
                self.assertEqual(registers, 22 if mode[1] == "E" else 0)
                self.assertEqual(receipt[2], 22 if mode[1] in ("M", "E") else 0)
                self.assertEqual(frames[0], 53 if mode[1] == "M" else 75)
                self.assertEqual(clocks[:3], [22, 22, 0])
                self.assertLessEqual(clocks[4], clocks[5])
                self.assertLessEqual(clocks[12], receipt[5])
                if mode[1] in ("S", "A", "E"):
                    self.assertEqual(clocks[3], 0)
                else:
                    self.assertEqual(clocks[3], 22)
                prior = right+skipped_right, raw_wrong, empty-skipped_right-skipped_wrong, lost
                self.assertEqual(logical.setdefault(mode[0], prior), prior)

    def test_price(self):
        for k in ("common", "separate"):
            for delay in (0, 12):
                for mode in paths(k):
                    totals = bill(self.data, k, delay, mode)
                    if mode.startswith("H"):
                        self.assertEqual(totals[4][-1], 10 if k == "common" else 66)
                    if mode == "I":
                        continue
                    result = compare(self.data, k, delay, mode, "I")
                    for metric in ("wall", "cpu"):
                        p = result[metric]
                        self.assertAlmostEqual(sum(p["directions_ns"])/2, p["delta_ns"], delta=0.01)
                        self.assertAlmostEqual(sum(p["drop_ns"]), 6*p["delta_ns"]-sum(p["paired_ns"]),
                                               delta=0.01)

    def test_controls(self):
        for mode, result in self.data["control"].items():
            self.assertEqual(result["delivery"][:5], [2, 1, 1, 0, 1])
            self.assertEqual(result["signals"], 2 if mode.endswith("+") else 0)
            for k, value in dict(accepted=2, confirmed=1, cleared=1, invalidated=1, replayed=1,
                                 direct=1, omitted=1).items():
                self.assertEqual(result["counts"][k], value)
