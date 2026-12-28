import json
from pathlib import Path
from unittest import TestCase

import numpy as np

from prefix import Q
from .feasibility import separator, witness


class Certificate(TestCase):
    def setUp(self):
        self.x = np.array([[0, 0, 1], [0, 1, 1], [1, 0, 1], [1, 1, 1]])

    def test_integer_separator_and_output_range(self):
        y = np.array([0, 1, 1, 1])
        weights, proof = separator(self.x, y)
        self.assertTrue(proof["exact"])
        w = np.asarray(weights[0][1])
        self.assertLessEqual(np.abs(w).sum(), 8*Q)
        self.assertGreater(np.min((2*y-1)*(self.x @ w)), 0)

    def test_infeasible_xor_has_positive_certificate(self):
        y = np.array([0, 1, 1, 0])
        w, proof = separator(self.x, y)
        self.assertIsNone(w)
        ids = proof["rows"]
        coef = np.asarray(proof["coefficients"])
        self.assertTrue((coef > 0).all())
        np.testing.assert_array_equal((coef*(2*y[ids]-1)) @ self.x[ids], np.zeros(3))

    def test_affine_and_odds_witnesses(self):
        a = np.array([.25, .5, .5, .75])
        exact = witness(self.x, np.c_[1-a, a])
        self.assertEqual(exact["worst_case_lower_bound"], 0)
        self.assertFalse(exact["unequal_odds_products"])
        a[0] = .125
        measured = witness(self.x, np.c_[1-a, a])
        self.assertAlmostEqual(measured["worst_case_lower_bound"], .125/4)
        self.assertTrue(measured["unequal_odds_products"])
        self.assertIsNone(witness(self.x[:3], np.c_[1-a, a][:3]))

    def test_results_record(self):
        recorded = json.loads(Path(__file__).with_name("results.json").read_bytes())
        for r in recorded.values():
            self.assertGreater(r["terminal_witness"]["worst_case_lower_bound"], 0)
            self.assertTrue(r["terminal_witness"]["unequal_odds_products"])
            union = r["union_oracle"]
            self.assertTrue(union["exact"])
            self.assertEqual(union["history_disagreement_rows"]+union["terminal_disagreement_rows"], 0)
            self.assertLessEqual(union["l1"], 8*Q)
            self.assertGreater(union["margin"], 0)
            self.assertGreater(r["history"]["terminal_disagreement_rows"],
                               r["frozen"]["terminal_disagreement_rows"])
