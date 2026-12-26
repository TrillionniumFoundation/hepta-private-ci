import unittest

import numpy as np
from outcome import utility
from policy_tree import Tree
from recursive_value import Law, branch, estimate, solve

from sweep import DEN, GOALS, Problem, classify, events


def fixture(seed, n=128):
    rng = np.random.default_rng(seed)
    law = Law(rng.integers(0, 9, n), np.arange(n) % 4, rng.integers(0, 4, n))
    target = rng.integers(0, 9, n)
    scores = rng.integers(-12, 13, (n, 5, 9)) / DEN
    allowed = rng.random((n, 9)) < 0.5
    allowed[np.arange(n), target] = True
    grades = rng.random((n, 5, 4))
    grades[..., 0] = classify(scores, allowed, 0, 0) == target[:, None]
    plan = solve(estimate(law, utility(grades)))[1]
    return Problem(law, scores, allowed, target, grades, plan)


class SweepTest(unittest.TestCase):
    def test_boundary(self):
        rng = np.random.default_rng(7131)
        l = rng.choice(
            [
                0,
                1 / DEN,
                -1 / DEN,
                23.0,
                1e-19,
                np.nextafter(-1 / DEN, 0),
                2.0**42,
                -(2.0**42),
            ],
            (31, 5, 9),
        )
        a = rng.random((31, 9)) < 0.45
        t = rng.integers(0, 9, 31)
        a[np.arange(len(t)), t] = True
        for c in range(9):
            h, s = events(l, a, t, c, 16)
            initial = (classify(l, a, c, -16) == t[:, None]).astype(int)
            for k in range(-16, 17):
                cur = classify(l, a, c, k)
                np.testing.assert_array_equal(cur == t[:, None], initial + s * (h <= k))

    def test_envelope(self):
        for seed in [9, 13]:
            obj = fixture(seed)
            best, lines = obj.search(10)
            self.assertEqual(set(best), set(GOALS))
            for c in [0, 4, 8]:
                for k in (-10, -8, -1, 0, 1, 7, 10):
                    u = obj.apply(c, k)
                    tab = estimate(obj.law, utility(u))
                    acc = obj.weight @ u[np.arange(len(u)), obj.source, 0]
                    fixed = branch(tab, obj.original)[0]
                    joint = solve(tab)[0]
                    np.testing.assert_allclose(
                        lines[c, :, k + 10], [acc, fixed, joint], rtol=0, atol=1.3e-12
                    )
            for j, g in enumerate(GOALS):
                pos = best[g]
                self.assertAlmostEqual(pos["value"], lines[:, j].max(), 11)

    def test_no_change(self):
        p = fixture(123)
        allowed = np.equal.outer(p.target, np.arange(9))
        grades = p.grades.copy()
        grades[..., 0] = 1
        obj = Problem(p.law, p.logits, allowed, p.target, grades, (Tree(0),) * 4)
        best, lines = obj.search(20)
        self.assertTrue(all(v["class"] == v["k"] == 0 for v in best.values()))
        self.assertTrue(np.all(lines[:, 0] == lines[0, 0, 0]))

    def test_validation(self):
        p = fixture(27)
        for c, k in [(-1, 0), (0, 4097), (10, 0), (0.5, 10)]:
            with self.assertRaises(ValueError):
                p.apply(c, k)
        p.grades[..., 0] = 1 - p.grades[..., 0]
        with self.assertRaises(AssertionError):
            Problem(p.law, p.logits, p.allowed, p.target, p.grades, p.original)


if __name__ == "__main__":
    unittest.main()
