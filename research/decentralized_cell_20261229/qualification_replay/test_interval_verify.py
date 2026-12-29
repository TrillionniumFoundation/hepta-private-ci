"""Small exact checks only: this module never imports or runs the original study."""
from decimal import Decimal
from fractions import Fraction
import unittest

import numpy as np

from interval_verify import (BINARY_STAKES, RATIONAL_STAKES, VARIANTS, audit_variant,
                             certifies_reported_first, classification, iter_enclosures)


def fraction_process(gain, variant):
    rational = (Fraction(1, 4), Fraction(1, 2), Fraction(9, 10))
    binary = tuple(Fraction.from_float(s) for s in (0.25, 0.5, 0.9))
    wealth = [[Fraction(1) for _ in range(3)] for _ in range(4)]
    for row in gain:
        for c, value in enumerate(row):
            g = Fraction.from_float(float(value))
            for k in range(3):
                if variant == "rounded_binary64_products":
                    factor = 1 + Fraction.from_float(float(value * (0.25, 0.5, 0.9)[k]))
                else:
                    factor = 1 + g * (rational if variant == "rational_stakes" else binary)[k]
                wealth[c][k] *= factor
        yield [sum(w) / 3 for w in wealth]


class DirectedIntervals(unittest.TestCase):
    def test_encloses_independent_fraction_products_all_variants(self):
        gain = np.array([[0.125, -0.75, 1.0, -1.0],
                         [-0.25, 0.5, -0.125, 0.75],
                         [np.nextafter(0.0, 1.0), 0.1, -0.1, 0.0],
                         [1.0, 1.0, 1.0, 1.0]], dtype=float)
        for variant in VARIANTS:
            for bounds, exact in zip(iter_enclosures(gain, variant), fraction_process(gain, variant)):
                for (lo, hi), value in zip(bounds, exact):
                    self.assertLessEqual(Fraction(lo), value)
                    self.assertGreaterEqual(Fraction(hi), value)

    def test_first_joint_crossing_matches_exact_rational_products(self):
        gain = np.ones((25, 4))
        expected = next(t for t, values in enumerate(fraction_process(gain, VARIANTS[0]), 1)
                        if min(values) >= 960)
        status = np.array([classification(b) for b in iter_enclosures(gain, VARIANTS[0])])
        self.assertTrue(certifies_reported_first(status, expected))
        self.assertFalse(certifies_reported_first(status, expected + 1))
        self.assertFalse(certifies_reported_first(status, None))

    def test_one_fixed_control_blocks_joint_claim(self):
        gain = np.ones((40, 4))
        gain[:, 2] = 0
        status = np.array([classification(b) for b in iter_enclosures(gain, VARIANTS[0])])
        self.assertTrue(certifies_reported_first(status, None))
        self.assertTrue(np.all(status == -1))

    def test_acceptance_can_precede_later_evidence_decline(self):
        gain = np.concatenate((np.ones((25, 4)), -np.ones((100, 4))))
        status = np.array([classification(b) for b in iter_enclosures(gain, VARIANTS[0])])
        first = int(np.flatnonzero(status == 1)[0] + 1)
        self.assertEqual(status[-1], -1)
        self.assertTrue(certifies_reported_first(status, first))

    def test_exact_threshold_is_inclusive(self):
        bounds = next(iter_enclosures(np.ones((1, 4)), VARIANTS[0]))
        self.assertTrue(all(lo == hi == Decimal("1.55") for lo, hi in bounds))
        self.assertEqual(classification(bounds, Decimal("1.55")), 1)

    def test_ambiguous_interval_is_not_forced_to_pass(self):
        gain = np.ones((2, 4))
        summary, status, _ = audit_variant(gain, VARIANTS[0], 2, 2,
                                           np.array([0, 15], dtype="u1"),
                                           precision=2, threshold=Decimal("2.5"))
        self.assertEqual(status[-1], 0)
        self.assertFalse(summary["certifies_original"])
        self.assertEqual(summary["ambiguous_prefixes"], [2])

    def test_binary_stake_change_can_change_a_near_boundary_decision(self):
        self.assertEqual(BINARY_STAKES[:2], RATIONAL_STAKES[:2])
        self.assertGreater(BINARY_STAKES[2], RATIONAL_STAKES[2])
        gain = np.ones((1, 4))
        threshold = Decimal("1.550000000000000003")
        rational = classification(next(iter_enclosures(gain, VARIANTS[0])), threshold)
        binary = classification(next(iter_enclosures(gain, VARIANTS[1])), threshold)
        self.assertEqual((rational, binary), (-1, 1))

    def test_nonfinite_and_out_of_bound_observations_fail(self):
        for value in (float("nan"), float("inf"), 1.0000000000000002, -1.0000000000000002):
            gain = np.zeros((1, 4))
            gain[0, 0] = value
            with self.assertRaises(ValueError):
                list(iter_enclosures(gain, VARIANTS[0]))


if __name__ == "__main__":
    unittest.main()
