from fractions import Fraction
from itertools import combinations, product
import json
from pathlib import Path
import unittest

from .frontier import frontier
from .private_draw import randomized
from .robust import evaluate, groups


BASE = Path(__file__).parent


class Prices(unittest.TestCase):
    def test_prefix(self):
        rows = groups()
        self.assertEqual(len(rows), 8)
        observed = json.loads((BASE/"robust.json").read_text())
        self.assertEqual(evaluate(rows), observed)
        points = frontier()
        self.assertEqual(points, json.loads((BASE/"frontier.json").read_text()))
        lookup = {r["probability"]: r for r in points["curve"]}
        worst = 0
        for point in observed["curves"]:
            p = Fraction(point["p"])
            if point["p"] in lookup:
                self.assertEqual(point["prefix"], lookup[point["p"]]["expected_reads_saved"])
            value = max(sum(sum(p*b if choose else a for a, b in g)
                            for choose, g in zip(mask, rows)) for mask in product((0, 1), repeat=8))
            self.assertEqual(Fraction(point["prefix"]), value)
            worst = max(worst, value-max(88, p*140))
        self.assertEqual(worst, 13)
        self.assertEqual(observed["error"]["1/10"], "28/5")
        self.assertEqual(next(i["potential"] for i in observed["adversarial"]
                              if i["robust"]["worst"] > 88), 74)

    def test_private_draw(self):
        observed = json.loads((BASE/"draw.json").read_text())
        self.assertEqual(randomized(groups()), observed)
        lower = [Fraction(q["worst"]) for q in observed["curve"]]
        self.assertEqual(next(k for k, x in enumerate(lower) if x > 88), 69)
        fixed = json.loads((BASE/"robust.json").read_text())
        for score, point in zip(lower, fixed["adversarial"], strict=True):
            self.assertGreaterEqual(score, point["robust"]["worst"])
        # Enumerate every availability assignment and all probabilities in sixths.
        # The grid contains the rate pair given by every threshold for this example.
        rows = [[(1, 3), (0, -1)], [(1, 2), (0, 0)]]
        for k, q in enumerate(randomized(rows)["curve"]):
            def paid_or_wait(a, b):
                def earn(subset):
                    return sum(u*w*int(i in subset)+(1-u)*x
                               for i, ((x, w), u) in enumerate(zip(rows[0]+rows[1], [a, a, b, b])))
                return min(earn(subset) for subset in combinations(range(4), k))
            brute = max(paid_or_wait(Fraction(a, 6), Fraction(b, 6))
                        for a, b in product(range(7), repeat=2))
            self.assertEqual(brute, Fraction(q["worst"]))

    def test_exact_minimax(self):
        rows = [[(3, 4), (-1, 1)], [(5, -2), (1, 10)], [(2, 5)]]
        values = evaluate(rows)["adversarial"]
        for k, facts in enumerate(values):
            choices = []
            for mask in product((0, 1), repeat=3):
                scores = []
                for available in map(set, combinations(range(5), k)):
                    n = score = 0
                    for bit, row in zip(mask, rows):
                        for a, b in row:
                            score += (b if n in available else 0) if bit else a
                            n += 1
                    scores.append(score)
                choices.append(min(scores))
            self.assertEqual(facts["robust"]["worst"], max(choices))


if __name__ == "__main__":
    unittest.main()
