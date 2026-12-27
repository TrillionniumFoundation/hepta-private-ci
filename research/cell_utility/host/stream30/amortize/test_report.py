"""Aggregate invariants, no SDK and no reference data required."""
from itertools import product
from pathlib import Path
from unittest import TestCase
import json

from .cost import compare


class Summary(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = json.loads(Path(__file__).with_name("results.json").read_text())

    def test_all_costs(self):
        x = self.record
        self.assertEqual(x["runners"], 7686)
        self.assertEqual(x["withdrawn"], 7)
        self.assertEqual(x["teacher"]["counts"]["accepted"], 6)
        self.assertEqual(sum(row[0] for row in x["teacher"]["messages"].values()), 14)
        self.assertEqual(set(x["panel"]), {"_".join(map(str, a)) for a in product(
            (32768, 1048576), (0, 12), range(8))})
        tasks = 0
        for group in x["panel"].values():
            self.assertEqual(set(group), set("GLUICJKVFR"))
            for method, (times, traffic, counts, work) in group.items():
                direct, warm, lazy, made, used, early, lost, right, wrong, empty, evicted, stale, hit, late = counts
                self.assertEqual(direct+lazy+hit, 24)
                self.assertEqual(made, used+lost)
                self.assertLessEqual(early, used)
                self.assertGreater(times[0], times[2])
                self.assertGreater(times[2], times[3])
                self.assertGreater(min(times+work), 0)
                self.assertEqual(traffic[0], 0 if method == "I" else (75 if method == "C" else 51))
                if method == "I":
                    self.assertEqual(traffic, [0]*4)
                else:
                    self.assertGreater(min(traffic), 0)
                if method == "U":
                    self.assertEqual(warm, 72)
                if method in "CJKVFR":
                    self.assertEqual(right+wrong+empty+late, 24)
                tasks += 24
        self.assertEqual(tasks, x["measured"])
        self.assertEqual(tasks, 7680)

    def test_active_withdrawal(self):
        c = self.record["control"]
        self.assertEqual(c["messages"]["demand"][0], 3)
        for key in ("accepted", "direct", "spec", "unused", "invalidated", "replayed"):
            self.assertEqual(c["counts"][key], 1)

    def test_repayment(self):
        x = self.record
        for n, lag in product((32768, 1048576), (0, 12)):
            for method, other in product("CV", "GLUI"):
                values = compare(x, n, lag, method, other)
                charged = compare(x, n, lag, method, other, True)
                for idx, key in enumerate(("wall", "cpu")):
                    recurring = sum(x["panel"][f"{n}_{lag}_{b}"][other][0][idx]
                                    - x["panel"][f"{n}_{lag}_{b}"][method][0][idx]
                                    for b in range(8))
                    self.assertEqual(values[key]["savings_ns"][-1], recurring-x["teacher"][key])
                    self.assertEqual(charged[key]["savings_ns"][-1], recurring-8*x["teacher"][key])
                    when = values[key]["sustained"]
                    if when is not None:
                        self.assertTrue(all(z > 0 for z in values[key]["savings_ns"][when//24-1:]))
                        self.assertLessEqual(values[key]["first"], when)
                    else:
                        self.assertLessEqual(values[key]["savings_ns"][-1], 0)

    def test_influence(self):
        x = self.record
        n, wait = 1048576, 12
        reference = compare(x, n, wait, "V", "G")
        rival = compare(x, n, wait, "V", "R")
        self.assertEqual(reference["wall"]["first"], 120)
        self.assertEqual(reference["wall"]["sustained"], 120)
        self.assertLess(min(reference["wall"]["leave_one_ns"]), 0)
        self.assertGreater(max(reference["wall"]["leave_one_ns"]), 0)
        self.assertLess(max(reference["cpu"]["leave_one_ns"]), 0)
        self.assertLess(max(rival["wall"]["leave_one_ns"]), 0)
        self.assertLess(max(rival["cpu"]["leave_one_ns"]), 0)
        self.assertEqual(rival["service"]["positive_batches"], 8)
        for b in range(8):
            pair = x["panel"][f"{n}_{wait}_{b}"]
            for mode in "VR":
                direct, _, _, made, used, _, lost = pair[mode][2][:7]
                self.assertEqual((direct+made, direct+used, lost), (30, 24, 6))
            self.assertEqual(pair["V"][2][4]-pair["R"][2][4], 12)
