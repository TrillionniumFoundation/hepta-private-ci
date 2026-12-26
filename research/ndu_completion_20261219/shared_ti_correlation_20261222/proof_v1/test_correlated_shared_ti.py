"""Eight finite algebra tests. Source only; no execution receipt is asserted."""
from fractions import Fraction as F
import unittest
from correlated_shared_ti import equal_reward_atoms, support2


def scope():
    return dict(input="input", target="target", label="label", law="law",
        reward_profile="eta5-linear-mac", eta=(5, 1),
        fee=(5902958103587057, 1 << 70), cost_profile="fixed-observed-linear-MAC", atoms=2)


class CorrelationTests(unittest.TestCase):
    def test_01_same_arguments_are_correlated_despite_interval_width(self):
        # Valid enclosure widths are irrelevant; neither enclosure is an input.
        a = [(0, 1, 2, -2, 3), (1, 1, 2, 7, 5)]
        b = [(0, 2, 4, -4, 6), (1, 3, 6, 14, 10)]
        self.assertTrue(equal_reward_atoms(scope(), scope(), a, b))

    def test_02_overlapping_enclosures_do_not_identify_arguments(self):
        a = [(0, 1, 2, 0, 1), (1, 1, 2, 0, 1)]
        b = [(0, 1, 2, 0, 1), (1, 1, 2, 1, 100)]
        self.assertFalse(equal_reward_atoms(scope(), scope(), a, b))

    def test_03_equal_average_argument_is_not_atomwise_equality(self):
        a = [(0, 1, 2, 0, 1), (1, 1, 2, 2, 1)]
        b = [(0, 1, 2, 1, 1), (1, 1, 2, 1, 1)]
        self.assertFalse(equal_reward_atoms(scope(), scope(), a, b))

    def test_04_changed_law_is_not_correlated_by_this_gate(self):
        a = [(0, 1, 2, 0, 1), (1, 1, 2, 1, 1)]
        b = [(0, 1, 4, 0, 1), (1, 3, 4, 1, 1)]
        self.assertFalse(equal_reward_atoms(scope(), scope(), a, b))

    def test_05_changed_context_or_fee_scope_is_rejected(self):
        a = [(0, 1, 2, 0, 1), (1, 1, 2, 1, 1)]
        for name, value in (("input", "other"), ("fee", (1, 7))):
            other = scope()
            other[name] = value
            with self.assertRaisesRegex(ValueError, "^same_scope$"):
                equal_reward_atoms(scope(), other, a, a)

    def test_06_duplicate_or_partial_atoms_are_rejected(self):
        a = [(0, 1, 2, 0, 1), (1, 1, 2, 1, 1)]
        with self.assertRaisesRegex(ValueError, "^ordered_positive_atoms$"):
            equal_reward_atoms(scope(), scope(), a, [(0, 1, 2, 0, 1), (0, 1, 2, 1, 1)])
        with self.assertRaisesRegex(ValueError, "^complete_atoms$"):
            equal_reward_atoms(scope(), scope(), a, a[:1])

    def test_07_wrong_token_quality_zero_does_not_freeze_pixel(self):
        fee = F(5902958103587057, 1 << 70)
        argument = 5 * fee * 14496
        a = [(i, 1, 2, argument.numerator, argument.denominator) for i in (0, 1)]
        self.assertTrue(equal_reward_atoms(scope(), scope(), a, a))
        before, after = [F(1, 4), F(1, 3)], [F(1, 8), F(1, 2)]
        self.assertNotEqual(support2([b - a for a, b in zip(before, after)]), 0)

    def test_08_rare_factor_and_same_mu_support_are_exact(self):
        tau = [F(1, 1 << 30), F(1, 1 << 29)]
        conditional = [-F(1, 8), F(1, 4)]
        delta = [p * q for p, q in zip(tau, conditional)]
        self.assertEqual([d / q for d, q in zip(delta, conditional)], tau)
        self.assertEqual(support2(delta), F(1541, 1 << 43))
        self.assertEqual(support2(tau), F(1537, 1 << 40))


if __name__ == "__main__":
    unittest.main()
