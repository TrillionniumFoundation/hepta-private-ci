"""Independent analytic cases for the paired exponential-moment screen."""

import math
import unittest

from paired_entropic_guard import compare_frozen_moment_candidates as screen


class PairedEntropicGuardTests(unittest.TestCase):
    def call(self, baseline, candidates, **kwargs):
        return screen(baseline, candidates, eta=2.0, payoff_lower=0.0,
                      payoff_upper=1.0, **kwargs)

    def test_equal_or_worse_candidate_keeps_incumbent(self):
        result = self.call([0.4] * 500, [[0.4] * 500, [0.6] * 500])
        self.assertIsNone(result["selected_index"])
        self.assertTrue(all(not row["passes_f64_screen"] for row in result["candidates"]))
        self.assertFalse(result["grants_execution_authority"])

    def test_large_improvement_and_ties_choose_lowest_moment(self):
        result = self.call([0.8] * 500, [[0.4] * 500, [0.2] * 500, [0.2] * 500])
        self.assertEqual(result["selected_index"], 1)
        self.assertAlmostEqual(result["candidates"][1]["empirical_root_ce_improvement"],
                               math.log(4.0) / 2.0)

    def test_multiple_checkpoint_family_increases_required_margin(self):
        one = self.call([0.65] * 359, [[0.5] * 359], comparison_count=1)
        many = self.call([0.65] * 359, [[0.5] * 359], comparison_count=27)
        self.assertTrue(one["candidates"][0]["passes_f64_screen"])
        self.assertFalse(many["candidates"][0]["passes_f64_screen"])
        self.assertGreater(many["one_sided_radius"], one["one_sided_radius"])

    def test_root_ce_uses_mean_exponential_moment(self):
        low = math.exp(-2.0)
        result = self.call([1.0, low], [[1.0, low]])
        expected = -math.log((1 + low) / 2.0) / 2.0
        self.assertAlmostEqual(result["incumbent_empirical_root_ce"], expected)
        self.assertNotAlmostEqual(result["incumbent_empirical_root_ce"], 0.5)

    def test_exact_binomial_false_promotion_probability(self):
        # Candidate outcomes yield normalized moments {exp(-2), 1}; with p=.55
        # on the worse moment, the candidate is worse than the midpoint baseline.
        # Sum the EXACT sampling probabilities of the screen's false promotions.
        n, probability_worse, alpha = 80, 0.55, 0.05
        low = math.exp(-2.0)
        midpoint = (1.0 + low) / 2.0
        probability_false = 0.0
        for worse_count in range(n + 1):
            row = [1.0] * worse_count + [low] * (n - worse_count)
            result = self.call([midpoint] * n, [row], alpha=alpha)
            if result["selected_index"] is not None:
                probability_false += (math.comb(n, worse_count)
                                      * probability_worse ** worse_count
                                      * (1 - probability_worse) ** (n - worse_count))
        self.assertGreater(probability_false, 0.0)
        self.assertLess(probability_false, alpha)

    def test_invalid_inputs_fail_before_selection(self):
        for baseline, candidates, extra in [
            ([], [[0.5]], {}), ([0.5], [], {}), ([0.5], [[0.5, 0.5]], {}),
            ([float("nan")], [[0.5]], {}), ([0.5], [[0.1]], {}),
            ([0.5], [[1.01]], {}), ([0.5], [[0.5]], {"comparison_count": 0}),
            ([0.5], [[0.5]], {"comparison_count": True}),
            ([0.5], [[0.5]], {"alpha": 0.0}),
        ]:
            with self.subTest(baseline=baseline, extra=extra), self.assertRaises(ValueError):
                self.call(baseline, candidates, **extra)


if __name__ == "__main__":
    unittest.main()
