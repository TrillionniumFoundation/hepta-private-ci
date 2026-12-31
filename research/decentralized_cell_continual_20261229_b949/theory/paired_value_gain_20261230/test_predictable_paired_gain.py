"""Finite exact controls; no model training or empirical coverage experiment."""
from collections import defaultdict
from fractions import Fraction as F
import json
import unittest

from paired_value_gain import ClipProfile, Interval
from predictable_paired_gain import (
    PREFIX, TRANSPORTED, conditional_prefix_bounds, transport_to_target,
    predictable_backup_gain,
)


def contains(interval, value):
    return interval.lo <= value <= interval.hi


def distribution_moments(probabilities):
    support = (F(-1), F(-1, 2), F(0))
    mean = sum(p * x for p, x in zip(probabilities, support))
    square = sum(p * x * x for p, x in zip(probabilities, support))
    return mean, square, square - mean * mean


class PredictableControls(unittest.TestCase):
    def test_adaptive_markov_all_prefixes_have_exact_joint_failure_mass(self):
        # P(B_1=1)=1/2; afterwards a flip has probability 3/4. Each marginal
        # stays fair, but outcomes are dependent and their conditional laws vary.
        table = {(0, 0, False): 1, (1, 1, False): 1}
        denominator = 2
        evaluated = 0
        for n in range(1, 97):
            checked = {}
            marked = defaultdict(int)
            for (ones, last, failed), weight in table.items():
                key = (ones, last)
                if key not in checked:
                    old = (-2,) * ones + (0,) * (n - ones)
                    new = tuple(-2 - x for x in old)
                    bounds = conditional_prefix_bounds(old, new, scale=2,
                        magnitude_units=2, proposal=1, delta=F(1, 5))
                    # Sum_{t<=n} E[B_t|F_{t-1}], evaluated on this actual path.
                    mean_b = (F(1, 2) + F(3, 4) * (n - 1)
                        - F(1, 2) * (ones - last)) / n
                    targets = (-mean_b, 2 * mean_b - 1, 1 - 2 * mean_b, F(0))
                    intervals = (bounds.old_mean, bounds.mean_difference,
                        bounds.second_moment_difference, bounds.variance_difference)
                    checked[key] = any(not contains(a, b) for a, b in zip(intervals, targets))
                    evaluated += 1
                marked[(ones, last, failed or checked[key])] += weight
            self.assertEqual(sum(marked.values()), denominator)
            table = marked
            if n != 96:
                following = defaultdict(int)
                for (ones, last, failed), weight in table.items():
                    for bit in (0, 1):
                        following[(ones + bit, bit, failed)] += weight * (1 if bit == last else 3)
                table = following
                denominator *= 4
        failed_mass = F(sum(w for (_, _, failed), w in table.items() if failed), denominator)
        self.assertGreater(failed_mass, 0)
        self.assertLessEqual(failed_mass, F(1, 5))
        print(json.dumps({"control": "exact_adaptive_markov_prefix_union", "prefixes": 96,
            "distinct_moment_states": evaluated, "path_count": str(1 << 96),
            "failure_mass_numerator": str(failed_mass.numerator),
            "failure_mass_denominator": str(failed_mass.denominator),
            "global_delta": "1/5", "random_trials": 0}))

    def test_shared_latent_is_covered_only_for_the_conditional_mixture(self):
        n = 8192
        for latent in (0, 1):
            bounds = conditional_prefix_bounds((-1,) * n, (-2 * latent,) * n,
                scale=2, magnitude_units=2, proposal=1, delta=F(1, 20))
            conditional_gain = F(1, 2) - (F(1, 2) + (n - 1) * latent) / n
            self.assertTrue(contains(bounds.mean_difference, conditional_gain))
            # Every one-time marginal is identical, yet the fixed unconditional
            # difference zero is excluded on both persistent latent paths.
            self.assertFalse(contains(bounds.mean_difference, F(0)))
            self.assertEqual(bounds.target_scope, PREFIX)

    def test_mixture_variance_includes_predictable_time_heterogeneity(self):
        values = (-2, 0) * 256
        conditional_means = tuple(F(x, 2) for x in values)
        mean = sum(conditional_means) / len(values)
        mixture_variance = sum(x * x for x in conditional_means) / len(values) - mean * mean
        self.assertEqual(mixture_variance, F(1, 4))
        self.assertNotEqual(mixture_variance, F(0))  # All per-time conditional variances are zero.
        bounds = conditional_prefix_bounds((-1,) * len(values), values, scale=2,
            magnitude_units=2, proposal=1, delta=F(1, 20))
        self.assertTrue(contains(bounds.variance_difference, mixture_variance))

    def test_exact_three_point_target_transports_cover_225_marginal_pairs(self):
        n = 4096
        old = (-4,) * (n // 2) + (-2,) * (n // 4) + (0,) * (n // 4)
        new = (-4,) * (n // 4) + (-2,) * (n // 2) + (0,) * (n // 4)
        base = conditional_prefix_bounds(old, new, scale=4, magnitude_units=4,
            proposal=7, delta=F(1, 20))
        p0, p1 = (F(1, 2), F(1, 4), F(1, 4)), (F(1, 4), F(1, 2), F(1, 4))
        choices = [(F(a, 4), F(b, 4), F(4 - a - b, 4))
            for a in range(5) for b in range(5 - a)]
        count = 0
        for q0 in choices:
            for q1 in choices:
                tv0 = sum(abs(x - y) for x, y in zip(p0, q0)) / 2
                tv1 = sum(abs(x - y) for x, y in zip(p1, q1)) / 2
                moved = transport_to_target(base, baseline_tv=tv0, candidate_tv=tv1,
                    drift_failure_probability=F(3, 100))
                a, b = distribution_moments(q0), distribution_moments(q1)
                targets = (a[0], b[0] - a[0], b[1] - a[1], b[2] - a[2])
                intervals = (moved.old_mean, moved.mean_difference,
                    moved.second_moment_difference, moved.variance_difference)
                self.assertTrue(all(contains(x, y) for x, y in zip(intervals, targets)))
                self.assertEqual(moved.failure_probability, F(2, 25))
                count += 1
        self.assertEqual(count, 225)

    def test_positive_prefix_gain_does_not_survive_unbounded_future_drift(self):
        n = 65536
        bounds = conditional_prefix_bounds((-2,) * n, (-1,) * n, scale=4,
            magnitude_units=4, proposal=1, delta=F(1, 20))
        profile = ClipProfile(F(1), Interval(F(-1), F(-1)), F(1), F(1))
        kwargs = dict(beta=F(0), old_fee=Interval(F(0), F(0)),
            fee_difference=Interval(F(0), F(0)),
            root_cost_difference=Interval(F(1, 100), F(1, 100)))
        self.assertGreater(predictable_backup_gain(bounds, profile, **kwargs).lo, F(0))
        moved = transport_to_target(bounds, baseline_tv=F(1), candidate_tv=F(1))
        self.assertLessEqual(predictable_backup_gain(moved, profile, **kwargs).lo, F(0))
        self.assertEqual(moved.target_scope, TRANSPORTED)

    def test_zero_transport_preserves_numeric_envelope_and_invalid_premises_refuse(self):
        bounds = conditional_prefix_bounds((-2, -1, 0), (-1, -1, -1), scale=2,
            magnitude_units=2, proposal=3, delta=F(1, 20))
        same = transport_to_target(bounds, baseline_tv=F(0), candidate_tv=F(0))
        for field in ("old_mean", "mean_difference", "second_moment_difference", "variance_difference"):
            self.assertEqual(getattr(bounds, field), getattr(same, field))
        for invalid in (True, 0.0, F(-1, 10), F(11, 10), F(1, 1 << 129)):
            with self.assertRaises((TypeError, ValueError)):
                transport_to_target(bounds, baseline_tv=invalid, candidate_tv=F(0))
        with self.assertRaises(ValueError):
            transport_to_target(bounds, baseline_tv=F(0), candidate_tv=F(0),
                drift_failure_probability=F(19, 20))
        with self.assertRaises(ValueError):
            transport_to_target(same, baseline_tv=F(0), candidate_tv=F(0))


if __name__ == "__main__":
    unittest.main(verbosity=2)
