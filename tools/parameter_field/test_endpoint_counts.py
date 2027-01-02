"""Independent arithmetic, saved observation, and phase-domain regressions."""
from decimal import Decimal, localcontext
from fractions import Fraction as F
import unittest

from .endpoint_counts import (Count, Interval, Shard, log_interval, merge_counts,
                              phase_parameter_region, probability_intervals)
from .endpoint_count_contraction import monotone_rate_region, ratio_interval


class EndpointCountsTests(unittest.TestCase):
    names = ("a:coarse", "a:medium", "a:precise", "forecast:1", "forecast:2")

    def counts(self, n, positives):
        return tuple(Count(name, n, k) for name, k in zip(self.names, positives))

    def test_disjoint_binary_blocks_equal_raw_concatenated_counts(self):
        raw = ((1, 0, 1, 1, 0, 0), (0, 0, 1, 0, 1, 0))
        names = ("x", "y")
        shards = tuple(Shard("law/time/initial", str(i), tuple(
            Count(name, 3, sum(row[i*3:(i+1)*3])) for name, row in zip(names, raw)))
            for i in range(2))
        expected = tuple(Count(name, 6, sum(row)) for name, row in zip(names, raw))
        self.assertEqual(merge_counts(shards, cohort="law/time/initial", query_names=names), expected)
        for bad in ((shards[0], shards[0]),
                    (shards[0], Shard("different", "1", shards[1].counts))):
            with self.assertRaises(ValueError):
                merge_counts(bad, cohort="law/time/initial", query_names=names)

    def test_simultaneous_radius_and_outward_conversion(self):
        counts = self.counts(1048576, (650863, 818082, 975498, 763678, 613101))
        boxes, info = probability_intervals(counts, probability_error=F(1, 2**40))
        self.assertEqual(info["exponent_integer"], 10)
        with localcontext() as context:
            context.prec = 80
            union = sum(2 * (-2 * c.trials *
                        (Decimal(info["radii"][c.query].numerator) /
                         info["radii"][c.query].denominator)**2).exp() for c in counts)
            self.assertLessEqual(union, Decimal("0.01"))
        for count in counts:
            radius = info["radii"][count.query]
            self.assertGreaterEqual(2 * count.trials * radius**2, 10)
            self.assertLess(2 * count.trials * (radius-F(1, 2**40))**2, 10)
            lower, upper = boxes[count.query].float_bounds()
            self.assertLessEqual(F.from_float(lower), boxes[count.query].lower)
            self.assertGreaterEqual(F.from_float(upper), boxes[count.query].upper)

    def test_log_enclosures_against_independent_decimal_log(self):
        values = (F(1), F(2), F(1, 2), F(1, 10**40), F(10**40),
                  F(2)**-500, F(2)**500, F(71, 29))
        with localcontext() as context:
            context.prec = 120
            for value in values:
                interval = log_interval(value)
                reference = (Decimal(value.numerator)/value.denominator).ln()
                self.assertLessEqual(Decimal(interval.lower.numerator)/interval.lower.denominator, reference)
                self.assertGreaterEqual(Decimal(interval.upper.numerator)/interval.upper.denominator, reference)

    def test_saved_counts_enclose_independently_computed_phase_inverse(self):
        # Independently computed 200-digit roots, not another call to this solver.
        fixtures = (
            (4096, (2598, 3225, 3791, 2967, 2358),
             "0.6846280046485616553158620733153224673874", "1.3280335519094932322952721089858925232855"),
            (65536, (40720, 51101, 60884, 47815, 38240),
             "0.9338013414609719083961485694923037036005", "1.0898740118647134492870298925492281923623"),
            (1048576, (650863, 818082, 975498, 763678, 613101),
             "0.9837760314000267985656925827419892503265", "1.0231494606524843437173657716470864273782"))
        for n, positives, true_low, true_high in fixtures:
            boxes, _ = probability_intervals(self.counts(n, positives), probability_error=F(1, 2**40))
            base = phase_parameter_region(boxes, sensors=("coarse", "medium", "precise"), anchor="precise")
            result = monotone_rate_region(boxes["forecast:1"], boxes["forecast:2"])
            low, high = result["rate"].lower, result["rate"].upper
            self.assertLessEqual(low, F(true_low))
            self.assertGreaterEqual(high, F(true_high))
            self.assertLess(F(true_low)-low, F(1, 2**35))
            self.assertLess(high-F(true_high), F(1, 2**35))
            self.assertLess(high-low, base["rate"].upper-base["rate"].lower)
            self.assertLessEqual(low, 1)
            self.assertGreaterEqual(high, 1)
            self.assertFalse(result["joint_reachability_established"])

    def test_unresolved_signal_and_exact_impossible_decay_differ(self):
        boxes = {name: Interval(F(1, 2), F(1, 2)) for name in self.names}
        options = {"sensors": ("coarse", "medium", "precise"), "anchor": "precise"}
        self.assertEqual(phase_parameter_region(boxes, **options)["status"], "unresolved_anchor_signal")
        boxes["a:precise"] = Interval(F(7, 8), F(7, 8))
        self.assertEqual(phase_parameter_region(boxes, **options)["status"], "family_intersection_empty")
        for name in ("forecast:1", "forecast:2"):
            boxes[name] = Interval(F(511, 1024), F(513, 1024))
        self.assertEqual(phase_parameter_region(boxes, **options)["status"], "unresolved_decay_signal")
        self.assertEqual(monotone_rate_region(boxes["forecast:1"], boxes["forecast:2"])["status"],
                         "unresolved_forecast_denominator")

    def test_contractor_domain_and_outside_range_fail_explicitly(self):
        with self.assertRaises(ValueError):
            ratio_interval(F(2), F(1, 2))
        result = monotone_rate_region(Interval(F(3, 4), F(3, 4)),
                                      Interval(F(1, 4), F(1, 4)))
        self.assertEqual(result["status"], "family_intersection_empty")
        q = Interval(F(3, 4), F(3, 4))
        result = monotone_rate_region(q, q)
        self.assertEqual(result["status"], "family_intersection_empty")


if __name__ == "__main__":
    unittest.main()
