"""Boundary checks that prevent silent removal of the finite-search contract."""

import unittest

import numpy as np

from dyadic_repair import synthesize


class FiniteSearchBoundaryTests(unittest.TestCase):
    def call(self, **overrides):
        kwargs = {"initial": np.array([0, 0, 1], dtype=np.float32),
                  "rows": [[1, 0, 0]], "rhs": [0], "mutable": [1, 2], "radius": 2}
        kwargs.update(overrides)
        return synthesize(**kwargs)

    def test_noninteger_and_unbounded_candidate_caps_reject(self):
        for value in (float("nan"), float("inf"), 100001, 0, -1, True, 25.0):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.call(max_candidates=value)

    def test_boolean_index_cannot_become_numpy_mask(self):
        with self.assertRaises(ValueError):
            self.call(mutable=[True])

    def test_boolean_radius_rejects(self):
        with self.assertRaises(ValueError):
            self.call(radius=True)

    def test_exact_declared_enumeration_limit(self):
        with self.assertRaises(ValueError):
            self.call(max_candidates=24)
        result = self.call(max_candidates=25)
        self.assertEqual(result["enumerated"], 25)
        self.assertEqual(result["status"], "found")


if __name__ == "__main__":
    unittest.main()
