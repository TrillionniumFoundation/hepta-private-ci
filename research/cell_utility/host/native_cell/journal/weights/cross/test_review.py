"""Independent, integer-only enumeration of the specified finite upper bound."""
from collections import Counter, defaultdict
import json
from itertools import combinations, product
from pathlib import Path
import unittest


def oracle():
    values = defaultdict(lambda: defaultdict(Counter))
    features = range(5)
    for valid, base, family in product(combinations(features, 3), (-1, 1), ("any", "one", "parity")):
        def answer(count):
            if family == "any":
                change = count > 0
            elif family == "one":
                change = count == 1
            else:
                change = count%2 == 1
            return -base if change else base

        queried = [(), *((i,) for i in features), valid[:2]]
        targets = [answer(len(set(x).intersection(valid))) for x in queried]
        first = targets[0]
        learned = {i for i in features if targets[i+1] != first}
        last = targets[-1]
        major = 1 if sum(targets)>0 else -1
        for size in (3, 4, 5):
            for x in combinations(features, size):
                k = len(learned.intersection(x))
                truth = answer(k)
                distances = [len(set(x).symmetric_difference(a)) for a in queried]
                nearest = targets[distances.index(min(distances))]
                results = dict(protected=(-first if k == 1 else last),
                               hand_reverse=(-first if k%2 else last),
                               frozen=-first, nearest=nearest, table=major)
                for arm, chosen in results.items():
                    values[family][arm]["errors"] += int(chosen != truth)
                    values[family][arm][f"k{k}_errors"] += int(chosen != truth)
    return values


class Totals(unittest.TestCase):
    def test_declared_worlds(self):
        data = json.loads(Path(__file__).with_name("results.json").read_text())
        actual, reference = data["aggregate"], oracle()
        self.assertEqual(set(actual), set(reference))
        aliases = {"partitioned": "protected", "hand": "protected", "pooled": "table"}
        for family in reference:
            self.assertEqual(len(actual[family]), 12)
            for arm, row in actual[family].items():
                self.assertEqual(row["completed"], row["tasks"])
                self.assertEqual(row["tasks"], 320)
                self.assertEqual(row["calls"], row["tasks"]+row["errors"])
                self.assertEqual([row[f"k{k}_n"] for k in (1, 2, 3)], [60, 180, 80])
                self.assertEqual(row["errors"], sum(row[f"k{k}_errors"] for k in (1, 2, 3)))
                match = aliases.get(arm, arm)
                if match in reference[family]:
                    for k, expected in reference[family][match].items():
                        self.assertEqual(row[k], expected, (family, arm, k))
            self.assertEqual(actual[family]["protected"]["support_miss"], 0)
        for arm in actual["one"]:
            errors = sum(actual[family][arm]["errors"] for family in actual)
            self.assertGreaterEqual(errors, 80)
        costs = data["costs"]
        self.assertEqual(costs["setup"]["worlds"], 60)
        self.assertEqual((costs["teaching"]["tasks"], costs["teaching"]["calls"]), (420, 630))
        self.assertEqual(costs["protected"]["loads"], 60)
        self.assertEqual(costs["protected"]["query_n"], 960)
        self.assertEqual(costs["protected"]["support_n"], 420)
        self.assertEqual(costs["protected"]["changed"], 40)
        self.assertEqual(costs["protected"]["weights"], 60*54)
        self.assertEqual((costs["cold"]["loads"], costs["cold"]["query_n"]), (960, 960))


if __name__ == "__main__":
    unittest.main()
