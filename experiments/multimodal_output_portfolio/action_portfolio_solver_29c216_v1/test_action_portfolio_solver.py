"""Independent Decimal exhaustive-vertex comparison and numerical contracts."""

from decimal import Decimal, localcontext
import itertools
import math
import random
import sys
import unittest

from action_portfolio_solver import normalized_log_ce, solve_bounded_logit_ce


def decimal_exhaustive(values, eta, span):
    """Independent box oracle: all vertices, 70-digit arithmetic, no sorting."""
    with localcontext() as context:
        context.prec = 70
        sensitivity = Decimal(str(eta))
        multiplier = Decimal(str(span)).exp()
        returns = [(-sensitivity * Decimal(str(q))).exp() for q in values]
        best = None
        for bits in itertools.product((0, 1), repeat=len(values)):
            weights = [multiplier if bit else Decimal(1) for bit in bits]
            ratio = sum(w * r for w, r in zip(weights, returns)) / sum(weights)
            if best is None or ratio < best:
                best = ratio
        return float(-best.ln() / sensitivity)


class SolverTests(unittest.TestCase):
    def test_threshold_matches_independent_all_vertices(self):
        randomizer = random.Random(20261225)
        checked = 0
        for size in range(1, 9):
            samples = [tuple(randomizer.uniform(-0.55, 1) for _ in range(size)),
                       tuple((i % 3) / 4 for i in range(size)),
                       (0.3125,) * size]
            for values in samples:
                for span in (0.0, 1.0, 5.4):
                    answer = solve_bounded_logit_ce(values, logit_span=span)
                    oracle = decimal_exhaustive(values, 4.0, span)
                    self.assertAlmostEqual(answer.value, oracle, delta=2e-13)
                    self.assertAlmostEqual(math.fsum(answer.probabilities), 1.0,
                                           delta=2e-15)
                    self.assertGreater(min(answer.probabilities), 0.0)
                    self.assertLessEqual(max(answer.log_probabilities)
                                         - min(answer.log_probabilities), span + 2e-14)
                    checked += 1
        self.assertEqual(checked, 72)

    def test_translation_and_common_log_offset(self):
        values = (-0.375, 0.0, 0.125, 0.75, 1.0)
        logits = (-1.0, 0.0, 2.0, -0.5, 1.5)
        original = normalized_log_ce(values, logits)
        translated = normalized_log_ce(tuple(q + 3 for q in values), logits)
        shifted = normalized_log_ce(values, tuple(x + 100 for x in logits))
        self.assertAlmostEqual(translated, original + 3, delta=2e-14)
        self.assertAlmostEqual(shifted, original, delta=2e-14)
        self.assertAlmostEqual(solve_bounded_logit_ce(tuple(q + 3 for q in values)).value,
                               solve_bounded_logit_ce(values).value + 3, delta=2e-14)

    def test_permutation_and_large_span(self):
        values = (-0.2, 0.7, 0.1, 0.5, 0.3)
        permutation = (3, 0, 4, 1, 2)
        first = solve_bounded_logit_ce(values)
        second = solve_bounded_logit_ce(tuple(values[i] for i in permutation))
        self.assertAlmostEqual(first.value, second.value, delta=2e-14)
        for j, i in enumerate(permutation):
            self.assertAlmostEqual(first.probabilities[i], second.probabilities[j], delta=2e-14)
        concentrated = solve_bounded_logit_ce(values, logit_span=700)
        self.assertAlmostEqual(concentrated.value, max(values), delta=2e-14)
        self.assertGreater(min(concentrated.probabilities), 0.0)

    def test_calibrated_softmax_is_not_policy_optimum(self):
        values = (1.0, 0.0, 0.0, 0.0, 0.0)
        calibrated = normalized_log_ce(values, tuple(4 * q for q in values))
        answer = solve_bounded_logit_ce(values)
        self.assertGreater(answer.value, calibrated)
        self.assertLess(answer.value, max(values))

    def test_reject_unrepresentable_or_invalid_problem(self):
        cases = [([], 4, 5.4), ([math.nan], 4, 5.4), ([1], 0, 5.4),
                 ([1], 4, -1), ([1], 4, 701), ([1e308, -1e308], 4, 5.4)]
        for values, eta, span in cases:
            with self.assertRaises(ValueError):
                solve_bounded_logit_ce(values, eta=eta, logit_span=span)
        with self.assertRaises(ValueError):
            normalized_log_ce((0.0, 1.0), (0.0,))

    def test_reject_nonfinite_final_ce_at_subnormal_sensitivity(self):
        values = (0.0,) + (sys.float_info.max,) * 63
        sensitivity = float.fromhex('0x0.0000000000001p-1022')
        with self.assertRaises(ArithmeticError):
            normalized_log_ce(values, (0.0,) * 64, sensitivity)


if __name__ == '__main__':
    unittest.main(verbosity=2)
