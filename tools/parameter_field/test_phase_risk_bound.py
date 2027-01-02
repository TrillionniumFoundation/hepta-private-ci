"""Fixed arithmetic regressions; no random samples, labels, or model calls."""
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR, localcontext
from fractions import Fraction as F
import unittest

from .endpoint_count_contraction import monotone_rate_region
from .endpoint_counts import Count, Interval, phase_parameter_region, probability_intervals
from .phase_risk_bound import (emission_divergence, midpoint_f32,
                               numerical_nll_correction, population_excess_nll_bound,
                               rate_divergence)


def independent_log(value):
    """Enclose an exact rational log without the implementation's series."""
    if value == 1:
        return F(0), F(0)
    with localcontext() as context:
        context.prec = 900
        context.rounding = ROUND_FLOOR
        low = Decimal(value.numerator)/value.denominator
        context.rounding = ROUND_CEILING
        high = Decimal(value.numerator)/value.denominator
        # ln is correctly rounded with ROUND_HALF_EVEN; adjacent decimals
        # enclose its exact value. Fraction arithmetic preserves cancellation.
        return F(low.ln().next_minus()), F(high.ln().next_plus())


def independent_divergence(actual, candidate, *, is_rate):
    if actual == candidate:
        return F(0), F(0)
    positive = independent_log(actual/candidate)
    if is_rate:
        return tuple(actual*x-actual+candidate for x in positive)
    negative = independent_log((1-actual)/(1-candidate))
    return tuple(actual*positive[i]+(1-actual)*negative[i] for i in (0, 1))


class PhaseRiskBoundTests(unittest.TestCase):
    def test_divergences_contain_independent_directed_log_intervals(self):
        cases = (
            (True, F(1), F(1)), (True, F(1, 2), F(3, 2)),
            (True, F(3, 2), F(1, 2)),
            # Saved count-region midpoint: KL interval width is about 7e-375.
            (True, F(69154524507, 68719476736), F(4220857, 4194304)),
            (False, F(5, 8), F(11, 16)),
            (False, F(31, 32), F(7, 8)),
            (False, F(13, 16), F(13, 16)))
        for is_rate, actual, candidate in cases:
            with self.subTest(rate=is_rate, actual=actual, candidate=candidate):
                low, high = independent_divergence(actual, candidate, is_rate=is_rate)
                measured = (rate_divergence if is_rate else emission_divergence)(actual, candidate)
                self.assertLessEqual(measured.lower, low)
                self.assertLessEqual(high, measured.upper)

    def test_saved_counts_to_shared_f32_field_and_population_bound(self):
        # Previously saved outputs; this test does not sample the model.
        names = ("a:coarse", "a:medium", "a:precise", "forecast:1", "forecast:2")
        positives = (650863, 818082, 975498, 763678, 613101)
        counts = tuple(Count(name, 1048576, k) for name, k in zip(names, positives))
        probabilities, _ = probability_intervals(counts, probability_error=F(1, 2**40))
        sensors = ("coarse", "medium", "precise")
        broad = phase_parameter_region(probabilities, sensors=sensors, anchor="precise")
        tight = monotone_rate_region(probabilities["forecast:1"], probabilities["forecast:2"])
        region = {"rate": Interval(max(broad["rate"].lower, tight["rate"].lower),
                                   min(broad["rate"].upper, tight["rate"].upper)),
                  **broad["accuracies"]}
        candidate = {name: midpoint_f32(box) for name, box in region.items()}
        self.assertEqual(candidate, {"rate": F(1.003462791442871),
                                     "coarse": F(0.6207113265991211),
                                     "medium": F(0.7801837921142578),
                                     "precise": F(0.9303073883056641)})
        reference_maxima = {}
        for name, box in region.items():
            values = [independent_divergence(p, candidate[name], is_rate=name == "rate")
                      for p in (box.lower, box.upper)]
            reference_maxima[name] = (max(v[0] for v in values), max(v[1] for v in values))
        original = dict(region), dict(candidate)
        for horizon in (F(761, 100), F(10013, 300), F(799, 75)):
            result = population_excess_nll_bound(region, candidate, expected_horizon=horizon,
                                                 expected_sensor_counts={s: F(8) for s in sensors})
            true_upper = horizon*reference_maxima["rate"][1]+8*sum(
                reference_maxima[s][1] for s in sensors)
            reported = result["expected_excess_nll_upper"]
            self.assertGreaterEqual(reported, true_upper)
            self.assertLess(reported-true_upper, F(1, 10**20))
        self.assertEqual((region, candidate), original)

    def test_exact_shared_parameters_have_zero_population_excess_bound(self):
        candidate = {"rate": F(1), "sensor": F(3, 4)}
        boxes = {name: Interval(value, value) for name, value in candidate.items()}
        result = population_excess_nll_bound(boxes, candidate, expected_horizon=F(100),
                                             expected_sensor_counts={"sensor": F(32)})
        self.assertEqual(result["contributions"], {"rate": F(0), "sensor": F(0)})
        self.assertEqual(result["expected_excess_nll_upper"], F(0))

    def test_rate_sensor_key_collision_is_rejected(self):
        with self.assertRaises(ValueError):
            population_excess_nll_bound({"rate": Interval(F(1, 2), F(3, 4))},
                                       {"rate": F(5, 8)}, expected_horizon=F(1),
                                       expected_sensor_counts={"rate": F(1)})

    def test_midpoint_and_divergences_reject_invalid_domains(self):
        # The singleton is between F32 values: rounding cannot produce a member.
        between = F(1)+F(1, 2**25)
        with self.assertRaises(ValueError):
            midpoint_f32(Interval(between, between))
        for actual, candidate in ((F(0), F(1)), (F(1), F(-1)), (1.0, F(1))):
            with self.assertRaises(ValueError):
                rate_divergence(actual, candidate)
        for actual, candidate in ((F(0), F(1, 2)), (F(1, 2), F(1))):
            with self.assertRaises(ValueError):
                emission_divergence(actual, candidate)

    def test_numerical_loss_correction_requires_a_valid_external_floor(self):
        floor, error = F(39, 128000), F(1, 5000000000000)
        correction = numerical_nll_correction(floor, error)
        low, _ = independent_log(1-error/floor)
        self.assertLessEqual(-low, correction)
        for invalid in (floor, floor+error, F(-1)):
            with self.assertRaises(ValueError):
                numerical_nll_correction(floor, invalid)


if __name__ == "__main__":
    unittest.main()
