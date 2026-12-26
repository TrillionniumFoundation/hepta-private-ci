"""Independent finite and executed-panel checks."""
from collections import Counter
from itertools import combinations
from pathlib import Path
import json
import unittest

BASE = Path(__file__).parent


def read(name):
    return json.loads((BASE/name).read_text())


def prediction_vectors():
    inputs = sorted((x for x in range(64) if 3 <= x.bit_count() <= 5 and x != 7),
                    key=lambda x: (17*x+5) % 64)
    for triple in combinations(range(6), 3):
        def n(x):
            return sum((x >> j) & 1 for j in triple)
        for flips in ((0, 1, 1, 1), (0, 1, 0, 0), (0, 1, 0, 1)):
            yield tuple(flips[n(x)] ^ flips[n(7)] for x in inputs)


class Recheck(unittest.TestCase):
    def test_joint_bounds(self):
        data = read("theory.json")
        labels = list(prediction_vectors())
        self.assertEqual(len(labels), 60)
        votes = [int(sum(column) > 30) for column in zip(*labels)]
        savings = [sum(x)-sum(a != y for a, y in zip(votes, x)) for x in labels]
        self.assertEqual(data["gains"], dict(Counter(map(str, savings))))
        self.assertEqual(data["saved"], sum(savings))
        self.assertEqual(data["opposite"], -sum(savings))
        for n in (0, 1, 4, 10, 20, 40):
            groups = {}
            for row, gain in zip(labels, savings):
                groups.setdefault(row[:n], []).append(gain)
            lo = sum(min(group)*len(group) for group in groups.values())
            hi = sum(max(group)*len(group) for group in groups.values())
            self.assertEqual(data["bands"][str(n)]["joint"], [lo, hi])
        self.assertEqual(data["bands"]["40"]["joint"], [sum(savings)]*2)

    def test_executions(self):
        finite = read("theory.json")
        total = read("results.json")["totals"]
        for key in ("model", "rule", "fallback"):
            service = total[key]["service"]
            errors = finite["cold_misses" if key == "fallback" else "taught_misses"]
            self.assertEqual((service["tasks"], service["errors"]), (2400, errors))
            self.assertEqual(service["reads"], 2400+errors)
            gate = total[key]["approvals"]
            checks = 2400 if key == "fallback" else 7200+service["reads"]
            self.assertEqual(gate["queries"], checks)
            self.assertEqual(gate["denied"], 2400 if key == "fallback" else 0)
            self.assertEqual((gate["sent"], gate["received"]), (checks*2, checks*2))
        self.assertEqual(total["spread"], finite["gains"])
        pair = total["pair"]
        self.assertEqual(pair["help"]+pair["harm"], finite["changes"]*60)
        self.assertEqual(pair["help"]-pair["harm"], finite["saved"])
        self.assertEqual(pair["saved"], finite["saved"])
        self.assertEqual(total["teaching"]["feedback"]["feedback_n"], 60)
        self.assertEqual(total["model"]["execution"]["bind"]["predict"]["n"], 2400)
        self.assertEqual(total["fallback"]["execution"]["bind"]["predict"]["n"], 2400)
        stop = total["withdraw"]["checks"]
        self.assertEqual((stop["consumer"], stop["source"], stop["withheld"]), (30, 30, 60))
        self.assertEqual(total["withdraw"]["approvals"]["denied"], 60)


if __name__ == "__main__":
    unittest.main()
