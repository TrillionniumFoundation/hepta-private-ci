"""Independent checks on aggregate costs and one-mask restrictions."""
from fractions import Fraction
from itertools import combinations
import json
from pathlib import Path
import unittest

from .prices import Reuse

HERE = Path(__file__).parent


def read(name):
    return json.loads((HERE/name).read_text())


def restriction(n, cases, path, targets):
    # Group score masses by counts, assigning each bin independently.
    values = [tuple(i for i in range(n) if mask & (1 << i)) for mask, _, _ in cases]
    rules = {"any": (1, 2, 3), "one": (1,), "parity": (1, 3)}

    def value(x, i):
        _, b, rule = cases[i]
        return b ^ int(sum((x >> f) & 1 for f in values[i]) in rules[rule])

    votes = [[value(x, i) for i in range(len(cases))] for x in targets]
    d = [sum(row) for row in votes]
    errors = sum(min(v, len(cases)-v) for v in d)
    count_loss = len(cases)*len(targets)
    possible = False
    for group in combinations(range(n), 3):
        def bucket(x):
            return sum((x >> f) & 1 for f in group)

        lock = {bucket(x): y for x, y in path}
        if any(lock[bucket(x)] != y for x, y in path):
            continue
        costs = [[0, 0] for _ in range(4)]
        valid = True
        signs = lock.copy()
        for x, v in zip(targets, d):
            slot = bucket(x)
            costs[slot][0] += v
            costs[slot][1] += len(cases)-v
            sign = int(v*2 > len(cases))
            if signs.setdefault(slot, sign) != sign:
                valid = False
        possible |= valid
        count_loss = min(count_loss, sum(c[lock[i]] if i in lock else min(c)
                                         for i, c in enumerate(costs)))
    direct = min(sum(len(cases)-v if row[i] else v for v, row in zip(d, votes))
                 for i in range(len(cases)))
    return errors, direct, count_loss, possible


class Aggregates(unittest.TestCase):
    def test_prices(self):
        old = read("../analytic.json")
        for n, data in read("curve.json").items():
            for depth, obj in data["horizons"].items():
                rows = obj["segments"]
                self.assertEqual(rows[0]["start"], "1")
                for side, row in [("joint", rows[0]), ("action", rows[-1])]:
                    other = old[n]["limits"][depth][side]
                    for k in ("reads", "demos", "errors"):
                        self.assertEqual(row[k], other[k])
                for a, b in zip(rows, rows[1:]):
                    at = Fraction(b["start"])
                    self.assertGreater(at, Fraction(a["start"]))
                    self.assertGreater(a["errors"], b["errors"])
                    self.assertEqual(a["reads"]+at*a["errors"], b["reads"]+at*b["errors"])
                    for row in rows:
                        self.assertLessEqual(a["reads"]+at*a["errors"],
                                             row["reads"]+at*row["errors"])

    def test_restrictions(self):
        for n, data in read("curve.json").items():
            engine = Reuse(int(n))
            for depth, obj in data["horizons"].items():
                for row in obj["segments"]:
                    if "models" not in row:
                        continue
                    info = row["models"]
                    total = info["total"]
                    width = info["widths"]
                    self.assertEqual(sum(width.values()), total["worlds"])
                    self.assertEqual(sum((26+16*int(w))*m for w, m in width.items()),
                                     total["weights"])
                    line, _, leaves = engine.tree(int(depth), Fraction(row["start"]))
                    self.assertEqual(line, (row["errors"], row["reads"], row["demos"]))
                    checks = [restriction(int(n), engine.candidates(state), path, engine.targets)
                              for state, path in leaves]
                    for i, k in enumerate(("errors", "rep_errors", "table_errors")):
                        self.assertEqual(sum(v[i] for v in checks), total[k])
                    self.assertEqual(sum(v[3] for v in checks), info["leaves"]["table"])
                    self.assertEqual(len(checks), total["leaves"])

    def test_delivery(self):
        curves = read("curve.json")
        for n, data in read("results.json")["dimensions"].items():
            for label in ["price7", "action7", "twice7"]+(["action8"] if n == "6" else []):
                actual = data["runs"][data["aliases"].get(label, label)]
                curve = curves[n]["horizons"][label[-1]]["segments"]
                expected = (curve[-1] if label.startswith("action") else curve[0]
                            if label == "price7" else
                            max((s for s in curve if Fraction(s["start"]) <= 2),
                                key=lambda s: Fraction(s["start"])))
                model, lesson = actual["model"], actual["lesson"]
                service, native = actual["service"], actual["native"]
                self.assertEqual(model["weights"], expected["models"]["total"]["weights"])
                self.assertEqual(actual["chosen"], expected["models"]["selected"])
                self.assertEqual(lesson["demos"], expected["demos"])
                self.assertEqual(lesson["reads"], expected["reads"])
                self.assertEqual(native["support_n"], lesson["demos"])
                self.assertEqual(native["loads"], lesson["worlds"])
                self.assertEqual(service["errors"], expected["errors"])
                self.assertEqual(service["done"], curves[n]["base"])
                self.assertEqual(service["reads"], service["done"]+service["errors"])
                self.assertEqual(native["query_n"], service["done"])


if __name__ == "__main__":
    unittest.main()
