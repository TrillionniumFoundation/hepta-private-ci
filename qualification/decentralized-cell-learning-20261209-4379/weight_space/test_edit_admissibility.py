"""Algebra controls, not model or performance experiments."""

import itertools
import unittest
from fractions import Fraction as Q

from edit_admissibility import AdmissibleEdit, IncompatibleEdit, solve_edit, verify_result


class EditAdmissibilityTests(unittest.TestCase):
    def test_underdetermined_minimum_norm(self):
        result = solve_edit([], [[1, 1, 0]], [[2]], features=3)
        self.assertEqual(result, AdmissibleEdit(((Q(1), Q(1), Q(0)),), 0, 1, 2, Q(2)))
        # Every other solution [1+t,1-t,s] costs exactly 2+2t^2+s^2.
        for t, s in itertools.product(range(-4, 5), repeat=2):
            self.assertEqual((1+t)**2 + (1-t)**2 + s*s, result.squared_norm + 2*t*t+s*s)

    def test_new_key_in_retained_span_rejects_with_witness(self):
        g, k, r = [[1, 0], [0, 1]], [[2, 3]], [[1]]
        result = solve_edit(g, k, r, features=2)
        self.assertIsInstance(result, IncompatibleEdit)
        self.assertTrue(verify_result(g, k, r, result))

    def test_dependent_new_targets_can_be_inconsistent(self):
        g, k, r = [], [[1, 2], [2, 4]], [[3, 5], [6, 11]]
        result = solve_edit(g, k, r, features=2)
        self.assertIsInstance(result, IncompatibleEdit)
        self.assertTrue(verify_result(g, k, r, result))

    def test_dependent_consistent_targets_are_allowed(self):
        g, k, r = [], [[1, 2], [2, 4]], [[3, 5], [6, 10]]
        result = solve_edit(g, k, r, features=2)
        self.assertEqual(result.delta, ((Q(3, 5), Q(6, 5)), (Q(1), Q(2))))
        self.assertEqual(result.free_dimensions_per_output, 1)
        self.assertTrue(verify_result(g, k, r, result))

    def test_guard_retention_and_multiple_outputs(self):
        g, k, r = [[1, 0, 1]], [[0, 2, 0], [1, 0, -1]], [[4, 2], [6, -2]]
        result = solve_edit(g, k, r, features=3)
        self.assertEqual(result.delta, ((Q(3), Q(2), Q(-3)), (Q(-1), Q(1), Q(1))))
        self.assertTrue(verify_result(g, k, r, result))

    def test_zero_keys(self):
        zero = solve_edit([], [[0, 0]], [[0]], features=2)
        self.assertEqual(zero, AdmissibleEdit(((Q(0), Q(0)),), 0, 0, 2, Q(0)))
        bad = solve_edit([], [[0, 0]], [[1]], features=2)
        self.assertTrue(verify_result([], [[0, 0]], [[1]], bad))

    def test_reordering_and_redundant_duplication_do_not_change_edit(self):
        base = solve_edit([[1, 0, 0]], [[1, 2, 1], [0, 0, 1]], [[4], [2]], features=3)
        other = solve_edit([[2, 0, 0], [1, 0, 0]],
                           [[0, 0, 1], [2, 4, 2], [1, 2, 1]], [[2], [8], [4]], features=3)
        self.assertEqual(base, other)

    def test_near_guard_direction_forces_amplification(self):
        for denominator in (10, 10**6, 10**18):
            result = solve_edit([[1, 0]], [[1, Q(1, denominator)]], [[1]], features=2)
            self.assertEqual(result.delta, ((Q(0), Q(denominator)),))
            self.assertEqual(result.squared_norm, Q(denominator**2))

    def test_guard_rows_do_not_preserve_unseen_keys(self):
        result = solve_edit([[1, 0]], [[0, 1]], [[1]], features=2)
        self.assertTrue(verify_result([[1, 0]], [[0, 1]], [[1]], result))
        unseen_change = sum(x*y for x, y in zip([1, 2], result.delta[0]))
        self.assertEqual(unseen_change, 2)

    def test_feature_expansion_can_resolve_exact_obstruction(self):
        old = solve_edit([[1]], [[1]], [[1]], features=1)
        expanded = solve_edit([[1, 0]], [[1, 1]], [[1]], features=2)
        self.assertIsInstance(old, IncompatibleEdit)
        self.assertEqual(expanded.delta, ((Q(0), Q(1)),))

    def test_finite_panel_is_not_nonlinear_global_preservation(self):
        # Features phi(x)=[1,x,x^2], retained x=+-1, new x=0.
        result = solve_edit([[1, -1, 1], [1, 1, 1]], [[1, 0, 0]], [[1]], features=3)
        self.assertEqual(result.delta, ((Q(1), Q(0), Q(-1)),))
        self.assertEqual(sum(a*b for a, b in zip([1, 10, 100], result.delta[0])), -99)

    def test_exact_input_validation(self):
        for features in (0, -1, True, 1.0):
            with self.assertRaises(ValueError):
                solve_edit([], [[1]], [[1]], features=features)
        with self.assertRaises(TypeError):
            solve_edit([], [[1.0]], [[1]], features=1)
        with self.assertRaises(ValueError):
            solve_edit([], [[1, 2]], [[1]], features=1)
        with self.assertRaises(ValueError):
            solve_edit([], [[1]], [[]], features=1)

    def test_independently_found_malformed_input_witnesses_are_rejected(self):
        cases = [
            ([], [[1], [1, 999]], [[1], [1]],
             AdmissibleEdit(((Q(1),),), 0, 1, 0, Q(1))),
            ([[]], [[1]], [[1]],
             IncompatibleEdit((Q(0), Q(1)), (Q(1),))),
            ([], [[1]], [[]], AdmissibleEdit((), 0, 1, 0, Q(0))),
            ([], [[1.0]], [[1]], AdmissibleEdit(((Q(1),),), 0, 1, 0, Q(1))),
        ]
        for g, k, r, outcome in cases:
            with self.subTest(guards=g, keys=k, targets=r):
                self.assertFalse(verify_result(g, k, r, outcome))


if __name__ == '__main__':
    unittest.main(verbosity=2)
