"""Independent synthetic checks of the planning inequalities and allocation."""

from decimal import Decimal, localcontext
from fractions import Fraction as F
from itertools import combinations
import json
import unittest

if __package__:
    from . import paired_budget as pb
else:
    import paired_budget as pb


def compositions(n, k):
    for cuts in combinations(range(1, n), k - 1):
        edges = (0, *cuts, n)
        yield tuple(b - a for a, b in zip(edges, edges[1:]))


def objective(weights, caps, counts):
    return sum(F(w)**2 * F(v) / n for w, v, n in zip(weights, caps, counts))


class PairedBudgetTests(unittest.TestCase):
    def test_equality_and_one_less(self):
        # The two square-root multipliers are exactly 2 and 3.
        got = pb.minimum([1], ["1/25"], "1/2", alpha="1/5", beta="1/10", margin="1/8")
        self.assertEqual(got, {
            "mode": "paired", "weights": ["1"], "variance_caps": ["1/25"],
            "margin": "1/8", "gap": "1/2", "alpha": "1/5", "beta": "1/10",
            "a": "4", "b": "9", "min_total": 4, "counts": [4], "scale": "1/100",
            "previous_counts": [3], "previous_scale": "1/75",
        })
        gap = F(1, 2) - F(1, 10**30)
        smaller = pb.minimum([1], ["1/25"], gap, alpha="1/5", beta="1/10")
        self.assertEqual(smaller["previous_counts"], got["counts"])

    def test_first_feasible_total(self):
        out = pb.minimum(["1/3", "2/3"], ["1/1000", "1/2000"], "1/2")
        self.assertEqual((out["counts"], out["previous_counts"], out["previous_scale"]),
                         ([1, 1], None, None))

    def test_all_small_compositions(self):
        for weights, caps in [
            (["1/2", "1/2"], ["1/25", "1/10"]),
            (["1/2", "1/3", "1/6"], ["1/100", "1/5", "1/20"]),
            (["1/4"] * 4, ["1/100000", "1/5", "1/4", "1/100"]),
            (["1/4"] * 4, ["1/10"] * 4),
        ]:
            size = len(weights)
            out = pb.minimum(weights, caps, "1/2", alpha="1/5", beta="1/10")
            # With A=4 and B=9 the bound is exactly S <= 1/100.
            opt = {}
            for n in range(size, 21):
                opt[n] = min(objective(weights, caps, c) for c in compositions(n, size))
            first = min(n for n, v in opt.items() if v <= F(1, 100))
            self.assertEqual(out["min_total"], first)
            for n, prefix in [(first, ""), (first - 1, "previous_")]:
                counts = out[prefix + "counts"]
                self.assertEqual(sum(counts), n)
                self.assertEqual(objective(weights, caps, counts), opt[n])
                self.assertEqual(F(out[prefix + "scale"]), opt[n])

    def test_separate_tail_allocation(self):
        out = pb.minimum(["1/2", "1/2"], None, "1/8", mode="separate")
        with localcontext() as ctx:
            ctx.prec = 60
            a, b = [Decimal(x.numerator) / x.denominator for x in map(F, (out["a"], out["b"]))]
            self.assertLess((-a / 2).exp(), Decimal(1) / 40)
            self.assertLess((-b / 2).exp(), Decimal(1) / 5)
            limit = (Decimal(1) / 8 / (a.sqrt() + b.sqrt()))**2
            for prefix in ("", "previous_"):
                x, y = out[prefix + "counts"]
                self.assertLessEqual(abs(x - y), 1)
                scale = (Decimal(1) / x + Decimal(1) / y) / 4
                self.assertEqual(scale <= limit, prefix == "")

    def test_same_total_wrong_mix(self):
        weights = ["1/2", "1/2"]
        caps = ["1/100", "9/100"]
        out = pb.minimum(weights, caps, "1/2", alpha="1/5", beta="1/10")
        n = out["min_total"]
        self.assertLessEqual(F(out["scale"]), F(1, 100))
        self.assertGreater(objective(weights, caps, [n // 2, n - n // 2]), F(1, 100))

    def test_repeatable_json_and_input_order(self):
        weights = ["0.4", "0.6"]
        caps = ["0.03", "0.02"]
        out = pb.minimum(weights, caps, "0.08")
        self.assertEqual((weights, caps), (["0.4", "0.6"], ["0.03", "0.02"]))
        again = pb.minimum((F(2, 5), F(3, 5)), ("3/100", "1/50"), "2/25")
        self.assertEqual(json.loads(json.dumps(out)), again)

    def test_invalid_design(self):
        for change in [
            {"weights": [0]}, {"weights": ["1/3"]}, {"weights": [True]},
            {"weights": [1.0]}, {"weights": "1"}, {"weights": []},
            {"variance_caps": []}, {"variance_caps": [0]}, {"variance_caps": ["2"]},
            {"variance_caps": None}, {"alpha": 0}, {"beta": -1},
            {"alpha": "4/5", "beta": "1/5"}, {"margin": "-1/8"},
            {"gap": 0}, {"gap": "1/0"}, {"gap": "1/2", "margin": "3/4"},
            {"mode": "separate"}, {"mode": "unknown"},
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                pb.minimum(**({"weights": [1], "variance_caps": ["1/4"], "gap": "1/4"}
                              | change))


if __name__ == "__main__":
    unittest.main()
