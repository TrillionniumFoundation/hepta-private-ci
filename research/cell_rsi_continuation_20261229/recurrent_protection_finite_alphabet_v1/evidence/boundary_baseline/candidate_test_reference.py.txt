from dataclasses import FrozenInstanceError, replace
from fractions import Fraction as Q
import itertools
import unittest

import numpy as np
from scipy.linalg import null_space

from .reference import assess_head_delta, make_system, reachable_space, word_features
from .witnesses import (
    common_invariant_positive,
    mixed_sequence_counterexample,
    singular_post_token_example,
    symbol_dependent_feature_example,
)


def dense_exact(matrix, vector):
    return tuple(sum((x * y for x, y in zip(row, vector)), Q(0)) for row in matrix)


def independent_word(system, word):
    lookup = {s.name: s for s in system.symbols}
    state = np.array(system.initial, dtype=np.float64)
    features = []
    for name in word:
        symbol = lookup[name]
        state = np.asarray(symbol.transition, dtype=np.float64) @ state
        features.append(np.asarray(symbol.feature_map, dtype=np.float64) @ state)
    return np.array(features)


class FiniteAlphabetTests(unittest.TestCase):
    def test_constant_symbol_protection_is_insufficient_for_mixed_word(self):
        system = mixed_sequence_counterexample()
        for name in ("a", "b"):
            for feature in word_features(system, (name,) * system.state_size):
                self.assertEqual(feature, (0, 1))
        self.assertEqual(word_features(system, ("a", "b"))[-1], (Q(1, 8), 1))
        self.assertEqual(word_features(system, ("b", "a"))[-1], (0, 1))
        state = np.array(system.initial, dtype=np.float64)
        for symbol in system.symbols:
            self.assertLess(np.linalg.norm(np.asarray(symbol.transition, float)[:2, :2], np.inf), 1)
        self.assertEqual(independent_word(system, ("a", "b"))[-1, 0], 0.125)
        np.testing.assert_array_equal(state, [0, 0, 1])

    def test_mixed_reachable_space_has_exact_capacity_exhaustion(self):
        system = mixed_sequence_counterexample()
        space = reachable_space(system)
        self.assertEqual(space.witness_words, ((), ("a",), ("a", "b")))
        self.assertEqual(len(space.basis), 3)
        self.assertEqual(space.feature_rank, 2)
        self.assertEqual(space.head_nullspace, ())
        report = assess_head_delta(system, space, ((1, 0),))
        self.assertFalse(report["exact_rational_all_finite_words_protected"])
        self.assertEqual(report["free_dimensions_per_head_row"], 0)
        self.assertEqual(space.transition_images, 6)

    def test_positive_common_space_preserves_nonzero_edit_and_outside_target(self):
        system = common_invariant_positive()
        space = reachable_space(system)
        delta = (Q(1, 16), Q(-1, 32), Q(0))
        report = assess_head_delta(system, space, (delta,))
        self.assertEqual((len(space.basis), space.feature_rank, len(space.head_nullspace)), (2, 2, 1))
        self.assertTrue(report["exact_rational_all_finite_words_protected"])
        self.assertEqual(report["exact_max_abs_residual"], "0")
        self.assertEqual(dense_exact((delta,), (0, 1, 1)), (Q(-1, 32),))
        for flag in ("actual_hcsn_model_parity_established",
                     "unbounded_floating_point_protection_established",
                     "production_adoption_established", "quality_improvement_claimed"):
            self.assertFalse(report[flag])

    def test_all_short_words_match_independent_numpy_replay(self):
        words_checked = tokens_checked = 0
        for factory in (mixed_sequence_counterexample, common_invariant_positive):
            system = factory()
            for length in range(1, 7):
                for word in itertools.product(("a", "b"), repeat=length):
                    exact = word_features(system, word)
                    numeric = independent_word(system, word)
                    np.testing.assert_array_equal(np.array(exact, dtype=np.float64), numeric)
                    if factory is common_invariant_positive:
                        self.assertTrue(all(feature[1] == 2 * feature[0] for feature in exact))
                    words_checked += 1
                    tokens_checked += length
        self.assertEqual((words_checked, tokens_checked), (252, 1284))

    def test_scipy_subspaces_agree_for_well_separated_examples(self):
        for factory in (mixed_sequence_counterexample, common_invariant_positive,
                        singular_post_token_example, symbol_dependent_feature_example):
            system = factory()
            space = reachable_space(system)
            rows = np.array(space.feature_columns, dtype=np.float64)
            self.assertEqual(np.linalg.matrix_rank(rows), space.feature_rank)
            independent_null = null_space(rows)
            exact_null = np.array(space.head_nullspace, dtype=np.float64).reshape(
                len(space.head_nullspace), system.feature_size
            ).T
            self.assertEqual(independent_null.shape[1], exact_null.shape[1])
            if exact_null.shape[1]:
                q, _ = np.linalg.qr(exact_null)
                np.testing.assert_allclose(q @ q.T, independent_null @ independent_null.T,
                                           rtol=0, atol=2e-14)

    def test_returned_basis_has_reachable_witnesses_and_closed_images(self):
        for factory in (mixed_sequence_counterexample, common_invariant_positive):
            system = factory()
            space = reachable_space(system)
            lookup = {s.name: s for s in system.symbols}
            for vector, word in zip(space.basis, space.witness_words):
                actual = system.initial
                for name in word:
                    actual = dense_exact(lookup[name].transition, actual)
                self.assertEqual(actual, vector)
                self.assertLessEqual(len(word), system.state_size - 1)
            basis = np.array(space.basis, dtype=np.float64).T
            for symbol in system.symbols:
                image = np.array(symbol.transition, dtype=np.float64) @ basis
                coefficients, _, _, _ = np.linalg.lstsq(basis, image, rcond=None)
                np.testing.assert_allclose(basis @ coefficients, image, rtol=0, atol=2e-14)
            self.assertEqual(space.transition_images, len(system.symbols) * len(space.basis))
            self.assertLessEqual(space.transition_images, len(system.symbols) * system.state_size)

    def test_post_token_factor_cannot_be_dropped_for_singular_maps(self):
        system = singular_post_token_example()
        space = reachable_space(system)
        self.assertEqual(len(space.basis), 2)
        self.assertEqual(space.feature_rank, 1)
        self.assertTrue(assess_head_delta(system, space, ((1, 0),))[
            "exact_rational_all_finite_words_protected"])
        self.assertEqual(word_features(system, ("a",) * 6), ((0, 1),) * 6)
        # Incorrect C*V also includes the unobserved pre-token state (1,1).
        wrong_rows = np.array(space.basis, dtype=np.float64)
        self.assertEqual(np.linalg.matrix_rank(wrong_rows), 2)

    def test_feature_map_must_remain_symbol_specific(self):
        system = symbol_dependent_feature_example()
        space = reachable_space(system)
        self.assertEqual(len(space.basis), 1)
        self.assertEqual(space.feature_rank, 2)
        self.assertEqual(word_features(system, ("a",))[-1], (0, 1))
        self.assertEqual(word_features(system, ("b",))[-1], (1, 1))

    def test_tiny_nonzero_mode_exposes_tolerance_rank_difference(self):
        system = mixed_sequence_counterexample(tiny_feature=True)
        space = reachable_space(system)
        self.assertEqual(space.feature_rank, 2)
        self.assertEqual(np.linalg.matrix_rank(np.array(space.feature_columns, float)), 1)
        shift = word_features(system, ("a", "b"))[-1][0]
        self.assertEqual(shift, Q(1, 2**63))
        self.assertGreater(shift, 0)
        self.assertLess(float(shift), 2e-5)
        self.assertFalse(assess_head_delta(system, space, ((1, 0),))[
            "exact_rational_all_finite_words_protected"])

    def test_exact_input_contract_rejects_implicit_coercions(self):
        identity = ((1, 0), (0, 1))
        for value in (True, np.bool_(True), np.int64(2**53 + 1), 1.0,
                      float("nan"), float("inf"), 1 + 2j, "1/2"):
            with self.subTest(value=repr(value)), self.assertRaises(ValueError):
                make_system({"a": (identity, identity)}, (value, 1))

    def test_shape_homogeneous_and_resource_budget_rejections(self):
        identity = ((1, 0), (0, 1))
        cases = [({}, (0, 1)), ({"a": (identity, identity)}, (0, 0)),
                 ({"a": (((1, 0), (0, 0)), identity)}, (0, 1)),
                 ({"a": (identity, ((1, 0), (1, 1)))}, (0, 1)),
                 ({"a": (identity, identity)}, (2**256, 1)),
                 ({"a": (identity, identity)}, (Q(1, 2**256), 1)),
                 ({"a": (identity, identity)}, iter((0, 1))),
                 ({"a": (identity, identity)}, [0] * 9 + [1]),
                 ({name: (identity, identity) for name in ("a", "b", "c", "d", "e")}, (0, 1)),
                 ({"a": (identity, identity), "b": (identity, ((0, 1),))}, (0, 1))]
        for operators, initial in cases:
            with self.subTest(initial=repr(initial)), self.assertRaises(ValueError):
                make_system(operators, initial)
        with self.assertRaises(ValueError):
            make_system({"a": (identity, identity)}, (0, 1), profile="actual-hcsn")

    def test_replay_refuses_undeclared_empty_or_unbounded_words(self):
        system = mixed_sequence_counterexample()
        for word in ((), ("missing",), ("a",) * 65, iter(("a",)), (True,)):
            with self.subTest(word=repr(word)), self.assertRaises(ValueError):
                word_features(system, word)

    def test_identity_and_immutable_data_binding(self):
        identity = [[1, 0], [0, 1]]
        operators = {"b": (identity, identity), "a": (identity, identity)}
        system = make_system(operators, [0, 1])
        reordered = make_system(dict(reversed(list(operators.items()))), [0, 1])
        self.assertEqual(system.identity, reordered.identity)
        identity[0][0] = 2
        self.assertEqual(system.symbols[0].transition[0][0], 1)
        with self.assertRaises(FrozenInstanceError):
            system.initial = (1, 1)
        changed = make_system(operators, [0, 1])
        self.assertNotEqual(system.identity, changed.identity)
        with self.assertRaises(ValueError):
            assess_head_delta(changed, reachable_space(system), ((1, 0),))

    def test_forged_space_cannot_approve_a_mixed_sequence_edit(self):
        system = mixed_sequence_counterexample()
        space = reachable_space(system)
        forged = replace(space, feature_columns=((Q(0), Q(0)),), feature_rank=0,
                         basis=(), witness_words=(), head_nullspace=())
        report = assess_head_delta(system, forged, ((1, 0),))
        self.assertFalse(report["exact_rational_all_finite_words_protected"])
        self.assertEqual(report["feature_rank"], 2)
        self.assertTrue(report["space_recomputed_from_validated_system"])
        self.assertEqual(word_features(system, ("a", "b"))[-1][0], Q(1, 8))

    def test_direct_system_construction_cannot_bypass_validation(self):
        system = mixed_sequence_counterexample()
        invalid = (
            replace(system, initial=(Q(1), Q(0), Q(1))),
            replace(system, state_size=100),
            replace(system, identity="0" * 64),
            replace(system, symbols=system.symbols + (system.symbols[0],) * 3),
        )
        for value in invalid:
            with self.subTest(value=value), self.assertRaises(ValueError):
                reachable_space(value)
        for action in (
            lambda: word_features(invalid[0], ("a",)),
            lambda: assess_head_delta(invalid[0], reachable_space(system), ((1, 0),)),
        ):
            with self.assertRaises(ValueError):
                action()


if __name__ == "__main__":
    unittest.main()
