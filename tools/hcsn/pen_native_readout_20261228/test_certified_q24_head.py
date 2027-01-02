"""Synthetic numerical comparisons. No data files, images or service access."""
import unittest
from unittest.mock import patch

import numpy as np

if __package__:
    from . import certified_q24_head as fast
    from . import q24_head as q
else:
    import certified_q24_head as fast
    import q24_head as q


def moments(law, examples):
    x = [features + [q.Q] for features, _ in examples]
    cols = list(zip(*x, strict=True))
    labels = [label for _, label in examples]
    gram = [sum(a*b for a, b in zip(left, right, strict=True)) for left in cols for right in cols]
    rhs = [q.Q * sum(a for a, y in zip(col, labels, strict=True) if y == label)
           for label in range(10) for col in cols]
    return dict(profile="hepta.head-learning.moments.q48.v1", sample_count=len(examples),
                contract_digest=q.contract_digest(law), gram_q48_decimal=list(map(str, gram)),
                rhs_q48_decimal=list(map(str, rhs)))


class TestCertified(unittest.TestCase):
    def setUp(self):
        self.law = q.contract("13"*32, "57"*32)
        self.examples = [([q.Q]+[0]*47, 0), ([-q.Q]+[0]*47, 1)]
        self.cell = "cell:synthetic"

    def compare(self, examples=None, mode="try-certified"):
        data = self.examples if examples is None else examples
        rec = moments(self.law, data)
        expected = q.candidate(self.cell, rec, self.law, len(data))
        result = fast.candidate(self.cell, rec, self.law, len(data), mode=mode)
        self.assertEqual(result.head, expected)
        self.assertEqual(q.head_digest(result.head), q.head_digest(expected))
        return result

    def test_default_exact(self):
        rec = moments(self.law, self.examples)
        result = fast.candidate(self.cell, rec, self.law, 2)
        self.assertEqual(result.mode, "exact")
        self.assertEqual(result.head, q.candidate(self.cell, rec, self.law, 2))

    def test_symmetric(self):
        self.assertEqual(self.compare().mode, "certified")

    def test_constant(self):
        self.assertEqual(self.compare([([q.Q]*48, 2)]*3).mode, "certified")

    def test_singleton(self):
        self.assertEqual(self.compare([([0]*48, 7)]).mode, "certified")

    def test_full_rank_and_all_targets(self):
        data = [([q.Q*int(i == j) for j in range(48)], i % 10) for i in range(49)]
        self.assertEqual(self.compare(data).mode, "certified")

    def test_repeated_rows(self):
        self.assertEqual(self.compare(self.examples*64).mode, "certified")

    def test_correlated_inputs(self):
        data = [([v*q.Q]*48, (v+8) % 10) for v in range(-8, 9)]
        self.compare(data)

    def test_near_half_whole_head_fallback(self):
        # One coefficient is Q^2 / (2*Q^2+1), strictly below 1/2, but its
        # proposed finite grid point is exactly 1/2.
        result = self.compare([([1]+[0]*47, 0), ([0]*48, 1)])
        self.assertEqual((result.mode, result.reason), ("exact-fallback", "rounding-bound"))
        self.assertEqual(result.head["weights_q24"][0], 0)

    def test_no_float_factor(self):
        with patch.object(np.linalg, "cholesky", side_effect=np.linalg.LinAlgError):
            self.assertEqual(self.compare().mode, "exact-fallback")

    def test_unsupported_factor_precision(self):
        with patch.object(np.linalg, "cholesky", return_value=np.zeros((48, 48))):
            self.assertEqual(self.compare().reason, "center-bound")

    def test_insufficient_solve_precision(self):
        with patch.object(np.linalg, "solve", return_value=np.zeros((49, 10))):
            self.assertEqual(self.compare().reason, "rounding-bound")

    def test_grid_range(self):
        with patch.object(np.linalg, "solve", return_value=np.full((49, 10), 2.0**26)):
            self.assertEqual(self.compare().reason, "grid-range")

    def test_contract_and_count(self):
        rec = moments(self.law, self.examples)
        replacements = [dict(self.law, prior_digest="04"*32),
                        dict(self.law, generation=2),
                        dict(self.law, action_ids=q.IDS[::-1])]
        for c in replacements:
            with self.assertRaises(ValueError):
                fast.candidate(self.cell, rec, c, 2, mode="try-certified")
        with self.assertRaises(ValueError):
            fast.candidate(self.cell, rec, self.law, 1, mode="try-certified")

    def test_no_implicit_selection(self):
        with self.assertRaises(ValueError):
            self.compare(mode="auto")


if __name__ == "__main__":
    unittest.main()
