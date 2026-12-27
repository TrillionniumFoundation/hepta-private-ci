"""Audit complete crossover assignments, all observations and bill invariants."""
from unittest import TestCase

from .pricing import read, bill, SETTINGS


class Report(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.x = read()

    def test_coverage(self):
        self.assertEqual((self.x["runners"], self.x["measured"], self.x["withdrawn"]), (9222, 9216, 7))
        self.assertEqual(self.x["sdk"], "0.30.0")
        self.assertEqual(len(self.x["sequence"]), 96)
        for method, kind, delay in SETTINGS:
            for manual in (0, 1):
                orders = []
                for b in range(6):
                    key = f"{method}_{kind}_{delay}_{manual}_{b}"
                    order, pre, post, trials = self.x["panel"][key]
                    orders.append(order)
                    self.assertGreater(min(pre[:2]+post[:2]), 0)
                    self.assertEqual(len(trials), 4)
                self.assertEqual(sorted(orders), ["MSSM"]*3+["SMMS"]*3)

    def test_clocks(self):
        for key, (order, _, _, runs) in self.x["panel"].items():
            logical = []
            for arm, trial in zip(order, runs, strict=True):
                (wall, usage), gc, service, end, messages, proofs, work, timing = trial
                self.assertGreater(wall, service)
                self.assertGreater(service, end)
                self.assertGreaterEqual(wall, gc[4])
                self.assertGreaterEqual(usage, gc[5])
                if key.split("_")[-2] == "1":
                    self.assertEqual(gc[:3], [0, 0, 1])
                self.assertEqual(proofs[:2], [24, 24])
                self.assertEqual(proofs[3:5], [0, 1])
                self.assertEqual(messages[0], 75-proofs[2])
                self.assertLessEqual(proofs[2], 22 if arm == "M" else 0)
                self.assertEqual(work[0]+work[1]+work[2]+work[5], 24)
                self.assertEqual(work[4], 24+work[1])
                self.assertEqual(timing[0], 22)
                self.assertEqual(timing[2], 0)
                self.assertLessEqual(timing[1], timing[0])
                self.assertLessEqual(timing[10], work[3])
                self.assertLessEqual(timing[4], timing[5])
                self.assertLessEqual(timing[12], proofs[5])
                for i in (3, 9, 10, 11):
                    self.assertLessEqual(timing[i], timing[1])
                if arm == "S":
                    self.assertEqual(timing[3:6], [0, 0, 0])
                logical.append(work[:3]+work[4:])
            self.assertTrue(all(item == logical[0] for item in logical))

    def test_price(self):
        for method, kind, delay in SETTINGS:
            for manual in (0, 1):
                detail = bill(self.x, method, kind, delay, manual)
                expected = [0]*2
                for b in range(6):
                    key = f"{method}_{kind}_{delay}_{manual}_{b}"
                    order, _, _, trials = self.x["panel"][key]
                    for code, row in zip(order, trials, strict=True):
                        for j in range(2):
                            expected[j] += row[0][j]*(1 if code == "M" else -1)
                self.assertEqual([v/2 for v in expected], detail["mean_delta_ns"][:2])
                self.assertEqual(sum(detail["drop_one_ns"]), 5*expected[0]/2)
                self.assertEqual(sum(detail["direction_ns"].values()), expected[0])

    def test_controls(self):
        for arm, report in self.x["control"].items():
            self.assertEqual(report["counts"]["accepted"], 5)
            self.assertEqual(report["counts"]["confirmed"], 1 if arm == "M" else 2)
            self.assertEqual(report["counts"]["replayed"], 1)
            self.assertEqual(report["counts"]["invalidated"], 1)
