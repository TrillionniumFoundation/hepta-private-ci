"""Fixed adversarial and constructive checks; independent arithmetic is stdlib only."""
from collections import Counter
from fractions import Fraction as Q
import copy
import unittest

import reference as r

CALLS = 0
OUTCOMES = Counter()
MAX_OPERATIONS = 0
MAX_BITS = 0


def solve(**kwargs):
    global CALLS, MAX_OPERATIONS, MAX_BITS
    CALLS += 1
    try:
        result = r.edit_head(**kwargs)
    except (r.InputRejected, r.WorkLimitExceeded, TypeError) as exc:
        OUTCOMES[type(exc).__name__] += 1
        raise
    OUTCOMES[result.status] += 1
    MAX_OPERATIONS = max(MAX_OPERATIONS, result.rational_arithmetic_operations)
    MAX_BITS = max(MAX_BITS, result.maximum_work_numerator_bits, result.maximum_work_denominator_bits)
    return result


def dot(a, b):
    return sum((Q(x) * Q(y) for x, y in zip(a, b)), Q(0))


def norm2(a):
    return sum((dot(row, row) for row in a), Q(0))


def basic():
    return dict(F=[[1], [0]], X=[[0], [1]], Y=[[1]], old_head=[[0, 0]], budget=1)


class ProtectedBudgetTests(unittest.TestCase):
    def test_full_rank_protection_rejects_nonzero_target(self):
        out = solve(F=[[1, 0], [0, 1]], X=[[0], [1]], Y=[[1]], old_head=[[3, 4]], budget=100)
        self.assertEqual((out.protected_rank, out.free_dimension, out.target_rank), (2, 0, 0))
        self.assertEqual(out.status, 'REJECTED_INCOMPATIBLE_TARGETS')
        self.assertIsNone(out.minimum_delta)
        self.assertIsNone(out.proposed_head)

    def test_full_rank_zero_target_accepts_unique_zero_at_zero_budget(self):
        out = solve(F=[[1, 0], [0, 1]], X=[[1], [2]], Y=[[0]], old_head=[[3, 4]], budget=0)
        self.assertTrue(out.accepted)
        self.assertEqual(out.minimum_delta, ((Q(0), Q(0)),))
        self.assertEqual(out.minimum_norm_squared, 0)
        self.assertEqual(out.proposed_head, ((Q(3), Q(4)),))

    def test_nonzero_freedom_does_not_help_orthogonal_target(self):
        out = solve(F=[[1], [0]], X=[[1], [0]], Y=[[Q(1, 32)]], old_head=[[0, 0]], budget=100)
        self.assertEqual((out.free_dimension, out.target_rank), (1, 0))
        self.assertEqual(out.status, 'REJECTED_INCOMPATIBLE_TARGETS')

    def test_nearly_orthogonal_target_is_exactly_over_budget(self):
        out = solve(F=[[1], [0]], X=[[1], [Q(1, 1024)]], Y=[[Q(1, 32)]],
                    old_head=[[0, 0]], budget=Q(1, 2))
        self.assertEqual(out.minimum_delta, ((Q(0), Q(32)),))
        self.assertEqual(out.minimum_norm_squared, 1024)
        self.assertEqual(out.budget_squared, Q(1, 4))
        self.assertEqual(out.status, 'REJECTED_PARAMETER_BUDGET')
        self.assertIsNone(out.proposed_head)

    def test_budget_equality_accepted_and_strict_excess_rejected(self):
        for epsilon, expected in [(Q(1, 16), True), (Q(1, 17), False)]:
            with self.subTest(epsilon=epsilon):
                out = solve(F=[[1], [0]], X=[[1], [epsilon]], Y=[[Q(1, 32)]],
                            old_head=[[0, 0]], budget=Q(1, 2))
                self.assertEqual(out.accepted, expected)
                self.assertEqual(out.minimum_norm_squared, 1 / (Q(1024) * epsilon**2))

    def test_multiple_dependent_targets_are_compatible(self):
        out = solve(F=[[1], [1], [0]], X=[[1, 2], [0, 0], [1, 2]], Y=[[1, 2]],
                    old_head=[[0, 0, 0]], budget=1)
        self.assertTrue(out.accepted)
        self.assertEqual(out.target_rank, 1)
        self.assertEqual(out.minimum_delta, ((Q(1, 3), Q(-1, 3), Q(2, 3)),))

    def test_multiple_dependent_targets_with_contradiction_reject(self):
        out = solve(F=[[1], [1], [0]], X=[[1, 2], [0, 0], [1, 2]], Y=[[1, 3]],
                    old_head=[[0, 0, 0]], budget=100)
        self.assertEqual(out.status, 'REJECTED_INCOMPATIBLE_TARGETS')
        self.assertIsNone(out.minimum_norm_squared)
        self.assertIsNone(out.proposed_head)

    def test_independent_targets_and_multiple_outputs_share_total_budget(self):
        args = dict(F=[[1], [0], [0]], X=[[0, 0], [1, 0], [0, 1]],
                    Y=[[1, 2], [-1, 1]], old_head=[[2, 3, 4], [-2, -3, -4]])
        out = solve(**args, budget=3)
        self.assertEqual(out.minimum_delta, ((Q(0), Q(1), Q(2)), (Q(0), Q(-1), Q(1))))
        self.assertEqual(out.minimum_norm_squared, 7)
        self.assertTrue(out.accepted)
        self.assertEqual(solve(**args, budget=2).status, 'REJECTED_PARAMETER_BUDGET')

    def test_independent_pythagorean_minimum_and_unique_solution(self):
        out = solve(F=[[1], [1], [0]], X=[[1], [0], [1]], Y=[[1], [-2]],
                    old_head=[[0, 0, 0], [0, 0, 0]], budget=2)
        wanted = ((Q(1, 3), Q(-1, 3), Q(2, 3)),
                  (Q(-2, 3), Q(2, 3), Q(-4, 3)))
        self.assertEqual(out.minimum_delta, wanted)
        self.assertEqual(out.minimum_norm_squared, Q(10, 3))
        # Solve the constraints independently: each null direction is (1,-1,-1).
        h = (Q(1), Q(-1), Q(-1))
        for t, u in [(Q(0), Q(0)), (Q(-3), Q(2)), (Q(1, 2), Q(-1, 3)), (Q(0), Q(1))]:
            alt = tuple(tuple(wanted[i][j] + shift * h[j] for j in range(3))
                        for i, shift in enumerate((t, u)))
            self.assertEqual([dot(row, (1, 1, 0)) for row in alt], [0, 0])
            self.assertEqual([dot(row, (1, 0, 1)) for row in alt], [1, -2])
            self.assertEqual(norm2(alt), Q(10, 3) + 3*t*t + 3*u*u)
            self.assertEqual(norm2(alt) == out.minimum_norm_squared, t == u == 0)

    def test_augmented_bias_coordinate_must_be_freely_editable(self):
        out = solve(F=[[1], [0], [1]], X=[[0], [1], [1]], Y=[[1]],
                    old_head=[[2, 3, 4]], budget=1)
        self.assertEqual(out.minimum_delta, ((Q(-1, 3), Q(2, 3), Q(1, 3)),))
        self.assertEqual(dot(out.minimum_delta[0], (1, 0, 1)), 0)
        self.assertEqual(dot(out.minimum_delta[0], (0, 1, 1)), 1)
        self.assertNotEqual(out.minimum_delta[0][-1], 0)

    def test_empty_protection_and_actual_old_head_output_change(self):
        old = [[Q(2, 3), -4]]
        out = solve(F=[[], []], X=[[1], [1]], Y=[[3]], old_head=old, budget=3)
        self.assertEqual(out.minimum_delta, ((Q(3, 2), Q(3, 2)),))
        self.assertEqual(out.minimum_norm_squared, Q(9, 2))
        self.assertEqual(dot(out.proposed_head[0], (1, 1)) - dot(old[0], (1, 1)), 3)

    def test_redundant_and_zero_protected_columns_do_not_change_edit(self):
        first = solve(**basic())
        args = basic()
        args['F'] = [[1, 2, 0], [0, 0, 0]]
        second = solve(**args)
        self.assertEqual(first.projector, second.projector)
        self.assertEqual(first.minimum_delta, second.minimum_delta)
        self.assertEqual(second.protected_rank, 1)
        self.assertNotEqual(first.input_sha256, second.input_sha256)

    def test_actual_inputs_recomputed_and_forged_projector_not_accepted(self):
        args = basic()
        first = solve(**args)
        self.assertTrue(first.accepted)
        args['F'][0][0], args['F'][1][0] = 0, 1
        second = solve(**args)
        self.assertEqual(second.status, 'REJECTED_INCOMPATIBLE_TARGETS')
        self.assertNotEqual(first.input_sha256, second.input_sha256)
        with self.assertRaises(TypeError):
            solve(**args, projector=((1, 0), (0, 1)))
        self.assertEqual(first.minimum_delta, ((Q(0), Q(1)),))

    def test_old_head_identity_and_input_arrays_are_not_mutated(self):
        args = basic()
        before = copy.deepcopy(args)
        first = solve(**args)
        self.assertEqual(args, before)
        args['old_head'][0][0] = 7
        second = solve(**args)
        self.assertNotEqual(first.input_sha256, second.input_sha256)
        self.assertEqual(first.minimum_delta, second.minimum_delta)
        self.assertEqual(second.proposed_head, ((Q(7), Q(1)),))

    def test_nonfinite_floats_complex_bool_and_nonbuiltin_containers_reject(self):
        for bad in (float('nan'), float('inf'), -float('inf'), 0.5, complex(1, 0), True, '1', None):
            for field in ('F', 'X', 'Y', 'old_head'):
                with self.subTest(bad_type=type(bad).__name__, field=field):
                    args = basic()
                    args[field][0][0] = bad
                    with self.assertRaises(r.InputRejected):
                        solve(**args)
        class ListSubclass(list):
            pass
        args = basic()
        args['F'] = ListSubclass(args['F'])
        with self.assertRaises(r.InputRejected):
            solve(**args)

    def test_dimension_empty_ragged_and_oversized_inputs_reject(self):
        changes = [
            ('old_head', []), ('old_head', [[]]), ('old_head', [[0]*9]),
            ('old_head', [[0, 0]]*5), ('F', [[1]]), ('F', [[1], [0, 1]]),
            ('F', [[0]*13, [0]*13]), ('X', [[], []]), ('X', [[0]*9, [0]*9]),
            ('X', [[0], [1], [2]]), ('Y', [[1, 2]]), ('Y', [[1], [2]])]
        for field, value in changes:
            with self.subTest(field=field, shape=str(value)[:60]):
                args = basic()
                args[field] = value
                with self.assertRaises(r.InputRejected):
                    solve(**args)

    def test_input_bits_and_invalid_budgets_reject(self):
        for large in (1 << 128, -(1 << 128), Q(1, 1 << 128)):
            args = basic()
            args['Y'] = [[large]]
            with self.assertRaises(r.InputRejected):
                solve(**args)
        for budget in (-1, Q(-1, 2), True, float('nan'), 1.0, 1 << 128):
            args = basic()
            args['budget'] = budget
            with self.assertRaises(r.InputRejected):
                solve(**args)

    def test_fixed_arithmetic_and_intermediate_bit_guards_fail_closed(self):
        work = r._Work()
        work.operations = r.MAX_ARITHMETIC_OPERATIONS
        with self.assertRaises(r.WorkLimitExceeded):
            work.add(Q(0), Q(0))
        self.assertEqual(work.operations, r.MAX_ARITHMETIC_OPERATIONS)
        work = r._Work()
        with self.assertRaises(r.WorkLimitExceeded):
            work.mul(Q(1 << (r.MAX_WORK_BITS - 1)), Q(2))

    def test_tiny_exact_reachable_direction_not_discarded_by_tolerance(self):
        tiny = Q(1, 1 << 100)
        out = solve(F=[[1], [0]], X=[[0], [tiny]], Y=[[tiny]], old_head=[[0, 0]], budget=1)
        self.assertTrue(out.accepted)
        self.assertEqual(out.target_rank, 1)
        self.assertEqual(out.minimum_delta, ((Q(0), Q(1)),))
        self.assertEqual(out.minimum_norm_squared, 1)

    def test_fraction_data_recanonicalized_and_invalid_denominator_rejected(self):
        odd = Q(1, 2)
        object.__setattr__(odd, '_numerator', 2)
        object.__setattr__(odd, '_denominator', 4)
        args = basic()
        args['Y'] = [[odd]]
        canonical = basic()
        canonical['Y'] = [[Q(1, 2)]]
        self.assertEqual(solve(**args).input_sha256, solve(**canonical).input_sha256)
        for denominator in (0, -2, True):
            bad = Q(1, 2)
            object.__setattr__(bad, '_denominator', denominator)
            args['Y'] = [[bad]]
            with self.assertRaises(r.InputRejected):
                solve(**args)

    def test_maximum_declared_dimensions_execute_without_budget_widening(self):
        out = solve(F=[[0]*12 for _ in range(8)],
                    X=[[int(i == j) for j in range(8)] for i in range(8)],
                    Y=[[int(i == j) for j in range(8)] for i in range(4)],
                    old_head=[[0]*8 for _ in range(4)], budget=2)
        self.assertTrue(out.accepted)
        self.assertEqual((out.protected_rank, out.free_dimension, out.target_rank), (0, 8, 8))
        self.assertEqual(out.minimum_norm_squared, 4)
        self.assertLessEqual(out.rational_arithmetic_operations, r.MAX_ARITHMETIC_OPERATIONS)


if __name__ == '__main__':
    unittest.main(verbosity=2)
