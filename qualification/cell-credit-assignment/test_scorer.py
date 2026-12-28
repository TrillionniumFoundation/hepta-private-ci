import unittest

import numpy as np

from scorer import Candidate, Observation, fit, score, select


class CandidateCreditTests(unittest.TestCase):
    def rows(self):
        return [Observation(str(i), i % 3,
                            (Candidate("a", 0.2), Candidate("b", 0.8)),
                            "a" if i % 2 else "b", float(i % 2), 0.5)
                for i in range(18)]

    def test_one_observed_candidate_and_no_double_counting(self):
        rows = self.rows()
        model = fit(rows, "positional")
        self.assertEqual(model["observed_rows_per_head"], [9, 9])
        with self.assertRaises(ValueError):
            fit(rows + [rows[0]], "shared_context")
        row = rows[0]
        duplicate = Observation(row.source, row.context, row.candidates[::-1],
                                row.chosen, row.failure, row.propensity)
        with self.assertRaises(ValueError):
            fit(rows + [duplicate], "shared_context")

    def test_reordering_preserves_same_training_problem(self):
        rows = self.rows()
        swapped = [Observation(row.source, row.context, row.candidates[::-1],
                               row.chosen, row.failure, row.propensity) for row in rows]
        for mode in ("shared_linear", "shared_context"):
            np.testing.assert_array_equal(fit(rows, mode)["weights"],
                                          fit(swapped, mode)["weights"])

    def test_equivariance_on_grid_and_identity_ties(self):
        positional = fit(self.rows(), "positional")
        models = [(positional, True), (fit(self.rows(), "shared_linear"), False),
                  (fit(self.rows(), "shared_context"), False)]
        for context in range(3):
            for left in (0.0, 0.1, 0.5, 0.9, 1.0):
                for right in (0.0, 0.1, 0.5, 0.9, 1.0):
                    pair = (Candidate("z", left), Candidate("a", right))
                    for model, symmetrize in models:
                        first = score(model, context, pair, symmetrize)
                        second = score(model, context, pair[::-1], symmetrize)
                        np.testing.assert_array_equal(first, second[::-1])
                        self.assertEqual(select(pair, first), select(pair[::-1], second))
        pair = (Candidate("z", 0.5), Candidate("a", 0.5))
        self.assertEqual(select(pair, [0.0, 0.0]), "a")
        self.assertEqual(select(pair[::-1], [0.0, 0.0]), "a")

    def test_symmetry_is_not_correctness(self):
        pair = (Candidate("safe", 0.1), Candidate("bad", 0.9))
        wrong = {"mode": "shared_linear", "weights": np.array([[-1.0, 1.0]])}
        self.assertEqual(select(pair, score(wrong, 0, pair)), "bad")
        self.assertEqual(select(pair[::-1], score(wrong, 0, pair[::-1])), "bad")

    def test_no_label_or_numeric_coercion(self):
        with self.assertRaises(ValueError):
            Candidate("a", float("nan"))
        with self.assertRaises(ValueError):
            Candidate("a", True)
        pair = (Candidate("a", 0.1), Candidate("b", 0.2))
        for chosen, propensity, failure in (("c", 0.5, 0.0), ("a", 0.0, 0.0),
                                            ("a", 0.5, True)):
            with self.assertRaises(ValueError):
                Observation("source", 0, pair, chosen, failure, propensity)


if __name__ == "__main__":
    unittest.main()
