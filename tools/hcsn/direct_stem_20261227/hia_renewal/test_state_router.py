"""Meaningful boundary and functional-admission checks; no native FFI calls."""
from dataclasses import replace
from fractions import Fraction as F
import itertools
import unittest

from . import state_router as router


def row_change(version, index=0, **changes):
    rows = list(version.rows)
    rows[index] = replace(rows[index], **changes)
    return replace(version, rows=tuple(rows))


def bias_edit(version, amount):
    row = version.rows[0]
    return row_change(version, biases=(row.biases[0]+amount, row.biases[1]))


class RouterAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.active = router.prepared_version()

    def test_actual_preparation_domain_and_registered_uniform_gain(self):
        bound = router.gain_bound(self.active)
        self.assertEqual(bound.row_lipschitz, (F(1, 4),)*4)
        self.assertEqual(bound.common_gain, F(27, 32))
        self.assertTrue(all(0 < gain <= F(3, 4) for gain in bound.actual_local_gains))
        self.assertGreater(len(set(self.active.coefficients)), 1)
        self.assertEqual(router.BUDGET, F(3276775, 12884901888))

    def test_same_transition_endpoint_anchor_and_refusal_retains_pending(self):
        first = bias_edit(self.active, F(1, 1024))
        second = bias_edit(first, F(1, 1024))
        pending, decision = router.stage(self.active, self.active, first)
        self.assertTrue(decision.accepted)
        self.assertEqual(decision.drift, F(3, 16384))
        self.assertTrue(router.admit(first, second).accepted)
        retained, decision = router.stage(self.active, pending, second)
        self.assertFalse(decision.accepted)
        self.assertEqual(decision.reason, "aggregate_functional_drift")
        self.assertEqual(decision.drift, F(3, 8192))
        self.assertIs(retained, pending)
        self.assertIsNot(retained, second)
        with self.assertRaisesRegex(router.RouterError, "existing_pending"):
            router.stage(self.active, second, self.active)

    def test_common_affine_shift_and_temperature_rescaling_are_zero_edits(self):
        row = self.active.rows[0]
        shift = tuple(F((-1)**k, 8) for k in range(8))
        shifted = row_change(self.active,
            features=tuple(tuple(a+b for a, b in zip(vector, shift)) for vector in row.features),
            biases=(F(3, 7), F(3, 7)))
        self.assertEqual(router.functional_drift(self.active, shifted), 0)
        self.assertEqual(router.gain_bound(shifted), router.gain_bound(self.active))
        scaled = row_change(self.active, features=tuple(
            tuple(2*a for a in vector) for vector in row.features), temperature=F(2))
        self.assertEqual(router.functional_drift(self.active, scaled), 0)

    def test_temperature_and_support_changes_are_checked_before_execution(self):
        lower_temperature = row_change(self.active, temperature=F(1, 2))
        decision = router.admit(self.active, lower_temperature)
        self.assertFalse(decision.accepted)
        self.assertEqual(decision.reason, "registered_common_circuit_gain")
        self.assertEqual(router.admit(self.active, row_change(self.active, support=(1, 3))).reason,
                         "support_changed")
        self.assertEqual(router.admit(self.active, row_change(self.active, temperature=F(0))).reason,
                         "positive_temperature")

    def test_actual_low_temperature_row_has_local_expansion(self):
        row = self.active.rows[0]
        strong = tuple(tuple(4*a for a in vector) for vector in row.features)
        candidate = row_change(self.active, features=strong, temperature=F(1, 8))
        self.assertEqual(router.admit(self.active, candidate).reason, "registered_common_circuit_gain")
        h = F(1, 64)
        states = [((router.Q//2, int((F(1, 2)+sign*h)*router.Q)), (0, router.Q//2),
                   (router.Q, router.Q//2), (router.Q//2, router.Q//2)) for sign in (-1, 1)]
        low_side = router.probability_interval(candidate.rows[0], states[0], 32)
        high_side = router.probability_interval(candidate.rows[0], states[1], 32)
        gain_lower = F(self.active.coefficients[0][0], router.Q)*(high_side[0]-low_side[1])/(2*h)
        self.assertGreater(gain_lower, 1)

    def test_local_affine_domain_drift_is_exact_at_box_corners(self):
        old = self.active.coefficients[0]
        db, g, rb, da, ra = old
        new = db-11, g+3, rb+7, da-5, ra+2
        maps = (new,)+self.active.coefficients[1:]
        candidate = replace(self.active, coefficients=maps)
        observed = F(0)
        for b, a in itertools.product((0, 1), repeat=2):
            before = (F(db*b+g*a+rb, router.Q), F(da*a+ra, router.Q))
            after = (F(new[0]*b+new[1]*a+new[2], router.Q),
                     F(new[3]*a+new[4], router.Q))
            observed = max(observed, *(abs(x-y) for x, y in zip(before, after)))
        self.assertEqual(router.functional_drift(self.active, candidate), observed)
        joint = bias_edit(candidate, F(1, 1024))
        self.assertEqual(router.functional_drift(self.active, joint), observed+F(3, 16384))

    def test_mutable_shapes_booleans_and_unbounded_rationals_refuse(self):
        malformed = [
            replace(self.active, rows=list(self.active.rows)),
            row_change(self.active, temperature=True),
            row_change(self.active, biases=(F(1, 2**64), F(0))),
            row_change(self.active, features=(tuple([F(0)]*7), tuple([F(0)]*8))),
            replace(self.active, coefficients=((True, 0, 0, 0, 0),)+self.active.coefficients[1:]),
            replace(self.active, coefficients=((router.Q, 0, 1, 0, 0),)+self.active.coefficients[1:]),
        ]
        for candidate in malformed:
            with self.subTest(candidate=candidate):
                self.assertFalse(router.admit(self.active, candidate).accepted)

    def test_interval_symmetry_and_exact_half_probability(self):
        row = self.active.rows[0]
        mid = ((router.Q//2, router.Q//2),)*4
        probability = router.probability_word(row, mid)
        self.assertEqual((probability.lower, probability.upper, probability.word),
                         (F(1, 2), F(1, 2), router.Q//2))
        plus = ((router.Q//2, 3*router.Q//4),)+mid[1:]
        minus = ((router.Q//2, router.Q//4),)+mid[1:]
        p, q = router.probability_word(row, plus), router.probability_word(row, minus)
        self.assertLessEqual(p.lower+q.lower, 1)
        self.assertGreaterEqual(p.upper+q.upper, 1)
        self.assertEqual(p.word+q.word, router.Q)

    def test_finite_rounding_exhaustion_is_explicit_and_nonpublishing(self):
        row = self.active.rows[0]
        flat = (tuple(F(0) for _ in range(8)),)*2
        row = replace(row, features=flat, biases=(F(-4), F(4)))
        state = ((router.Q//2, router.Q//2),)*4
        with self.assertRaisesRegex(router.RouterError, "probability_rounding_unresolved"):
            router.probability_word(row, state, orders=(8,))
        completed = router.probability_word(row, state)
        self.assertGreater(completed.order, 8)
        self.assertTrue(0 <= completed.lower <= completed.upper <= 1)
        for orders in ((), (16, 8), (8, 8), (129,), (True,)):
            with self.subTest(orders=orders), self.assertRaises(router.RouterError):
                router.probability_word(row, state, orders=orders)

    def test_half_up_is_used_at_both_physical_rounding_steps(self):
        rows = tuple(replace(row, features=(tuple(F(0) for _ in range(8)),)*2)
                     for row in self.active.rows)
        coefficients = ((router.Q//2, 0, 0, router.Q//2, 0),)*4
        version = router.Version(coefficients, rows)
        state = ((0, 0), (0, 0), (1, 1), (0, 0))
        result = router.evaluate(version, state)
        self.assertEqual(result.words[0], (1, 1))
        self.assertEqual(result.local_integer_evaluations, 4)
        self.assertLessEqual(result.error_upper, router.EPSILON)

    def test_actual_profile_evaluation_keeps_domain_and_error_bound(self):
        state = ((0, router.Q), (router.Q, 0), (router.Q//3, router.Q//7),
                 (router.Q//2, router.Q//2))
        result = router.evaluate(self.active, state)
        self.assertLessEqual(result.error_upper, router.EPSILON)
        self.assertTrue(all(0 <= word <= router.Q for pair in result.words for word in pair))
        self.assertTrue(all(0 <= p.word <= router.Q for p in result.probabilities))
        with self.assertRaisesRegex(router.RouterError, "state_word_domain"):
            router.evaluate(self.active, ((True, 0),)+state[1:])


if __name__ == "__main__":
    unittest.main()
