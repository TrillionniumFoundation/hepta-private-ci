"""Functional paired-moment tests; fixtures do not establish physical admission."""
from dataclasses import replace
from decimal import Decimal, localcontext
from fractions import Fraction as F
import unittest

from finite_cost_envelope import EnvelopeError
from uniform_moments import JointReading, UniformPortfolioRequest, bound_uniform_portfolio

CASES = []


def request(rows, **changes):
    readings = tuple(JointReading("row-" + str(i), "fixture", tuple(row),
                                 tuple(F(0) for _ in row))
                     for i, row in enumerate(rows))
    base = UniformPortfolioRequest(
        "law", "encoder", "cohort", "net-payoff", len(rows[0]), len(rows),
        F(0), F(1), F(1), F(1, 16), F(1, 20), F(0), 10, F(3), 32, readings)
    return replace(base, **changes)


def call(req, weights):
    journal = {}
    try:
        return bound_uniform_portfolio(req, weights, journal=journal)
    finally:
        CASES.append({
            "status": journal.get("status"), "rows": journal.get("completed_rows"),
            "checked_operations": journal.get("arithmetic_total"),
            "batch_count": len(journal.get("completed_batches", [])),
            "first_error": journal.get("first_error"),
        })


class UniformMomentTests(unittest.TestCase):
    def test_exact_interior_candidate_and_signed_covariance(self):
        result = call(request(((F(29, 40), F(3, 20)), (F(9, 40), F(13, 20)))),
                      (F(7, 8), F(1, 8)))
        self.assertEqual(result["empirical_mean"], F(149, 320))
        self.assertEqual(result["empirical_variance"], F(9, 256))
        self.assertEqual(result["empirical_ndu_interval"], (F(9, 20), F(9, 20)))
        self.assertEqual(result["empirical_regret_upper"], F(0))
        self.assertEqual(result["gradient_intervals"], ((F(7, 16), F(7, 16)),) * 2)
        self.assertEqual(result["covariance_with_payoff"], (F(3, 64), F(-3, 64)))
        self.assertFalse(any(result[name] for name in (
            "physical_law_admitted", "physical_affinity_admitted",
            "fixed_iid_cohort_admitted", "measurement_coverage_admitted",
            "paid_cost_admitted")))

    def test_paired_cross_terms_and_common_random_cost(self):
        paired = call(request(((F(1), F(0)), (F(0), F(1)))), (F(1, 2), F(1, 2)))
        self.assertEqual(paired["centered_raw_moments"],
                         ((F(1, 4), F(-1, 4)), (F(-1, 4), F(1, 4))))
        self.assertEqual(paired["empirical_variance"], F(0))
        shared = call(request(((F(0), F(1, 2)), (F(1, 2), F(1)))),
                      (F(1, 2), F(1, 2)))
        self.assertEqual(shared["empirical_mean"], F(1, 2))
        self.assertEqual(shared["empirical_variance"], F(1, 16))
        self.assertEqual(shared["covariance_with_payoff"], (F(1, 16), F(1, 16)))

    def test_7562_rows_exact_confidence_witness(self):
        rows = tuple((F(1, 2),) * 4 for _ in range(7562))
        result = call(request(rows, confidence_radius=F(9, 350)), (F(1, 4),) * 4)
        self.assertEqual(result["completed_rows"], 7562)
        self.assertEqual(len(result["completed_batches"]), 119)
        self.assertEqual(result["coordinate_count"], 14)
        self.assertEqual(result["empirical_mean"], F(1, 2))
        self.assertEqual(result["empirical_variance"], F(0))
        self.assertEqual(result["empirical_regret_upper"], F(0))
        self.assertLessEqual(result["population_regret_upper"], F(9, 100))
        self.assertEqual(sum(b["checked_operations"] for b in result["completed_batches"]),
                         7562 * 31)
        self.assertNotIn("active_batch", result)

    def test_beta_times_width_above_one_is_supported(self):
        result = call(request(((F(1), F(0)), (F(0), F(1))), beta=F(4)),
                      (F(1, 2), F(1, 2)))
        self.assertEqual(result["empirical_ndu_interval"], (F(1, 2), F(1, 2)))
        self.assertEqual(result["empirical_regret_upper"], F(0))
        self.assertGreater(result["uniform_ndu_error_upper"], 0)

    def test_measurement_rms_rounds_outward(self):
        req = request(((F(1, 4), F(3, 4)), (F(3, 4), F(1, 4))))
        rows = (replace(req.readings[0], error_radii=(F(1, 2), F(0))),
                replace(req.readings[1], error_radii=(F(0), F(1, 4))))
        result = call(replace(req, readings=rows, measurement_alpha=F(1, 100)),
                      (F(1, 2), F(1, 2)))
        self.assertEqual(result["measurement_radius_mean"], F(3, 8))
        lower, upper = result["measurement_radius_rms_interval"]
        self.assertLessEqual(lower * lower, F(5, 32))
        self.assertGreaterEqual(upper * upper, F(5, 32))
        self.assertEqual(result["joint_failure_budget"], F(3, 50))

    def test_zero_width_and_risk_neutral_maximum_dimension(self):
        fixed = call(request(((F(2, 5),) * 3,), support_low=F(2, 5),
                             support_high=F(2, 5), beta=F(100)), (F(1, 3),) * 3)
        self.assertEqual(fixed["population_regret_upper"], F(0))
        values = tuple(F(i, 16) for i in range(16))
        neutral = call(request((values,), beta=F(0), confidence_exponent=13),
                       (F(1, 16),) * 16)
        self.assertEqual(neutral["coordinate_count"], 152)
        self.assertEqual(neutral["empirical_mean"], F(15, 32))
        self.assertEqual(neutral["empirical_regret_upper"], F(15, 32))
        self.assertIsNone(neutral["empirical_risk_root"])

    def test_coarse_root_encloses_endpoint_objective(self):
        req = request(((F(29, 40), F(3, 20)), (F(9, 40), F(13, 20))),
                      root_precision_bits=0)
        result = call(req, (F(1), F(0)))
        with localcontext() as context:
            context.prec = 90
            actual = Decimal(19) / 40 - (Decimal(2).sqrt() - 1) / 16
            low, high = result["empirical_ndu_interval"]
            self.assertLessEqual(Decimal(low.numerator) / low.denominator, actual)
            self.assertGreaterEqual(Decimal(high.numerator) / high.denominator, actual)
        self.assertGreater(result["empirical_regret_upper"], 0)

    def test_bad_inputs_preserve_failed_prefix(self):
        req = request(((F(1, 2), F(1, 2)), (F(1, 2), F(1, 2))))
        broken = [
            (replace(req, fixed_n=3), (F(1, 2), F(1, 2))),
            (replace(req, dimension=True), (F(1, 2), F(1, 2))),
            (replace(req, readings=(req.readings[0], req.readings[0])), (F(1, 2), F(1, 2))),
            (replace(req, confidence_exponent=0), (F(1, 2), F(1, 2))),
            (replace(req, confidence_radius=F(0)), (F(1, 2), F(1, 2))),
            (replace(req, measurement_alpha=F(19, 20)), (F(1, 2), F(1, 2))),
            (replace(req, support_high=F(-1)), (F(1, 2), F(1, 2))),
            (replace(req, beta=1.0), (F(1, 2), F(1, 2))),
            (req, (F(-1), F(2))), (req, (F(1, 4), F(1, 4))),
        ]
        for field, value in (("values", (F(2), F(0))),
                             ("error_radii", (None, F(0))),
                             ("error_radii", (F(-1), F(0)))):
            row = replace(req.readings[1], **{field: value})
            broken.append((replace(req, readings=(req.readings[0], row)),
                           (F(1, 2), F(1, 2))))
        for candidate, weights in broken:
            with self.subTest(candidate=candidate):
                with self.assertRaises(EnvelopeError):
                    call(candidate, weights)
                self.assertEqual(CASES[-1]["status"], "FAILED_PREFIX_RETAINED")

    def test_overflow_retains_completed_64_row_checkpoint(self):
        req = request(tuple((F(1, 2), F(1, 2)) for _ in range(65)))
        last = replace(req.readings[-1], values=(F(1, (1 << 200) + 1), F(1, 2)))
        journal = {}
        with self.assertRaises(EnvelopeError):
            bound_uniform_portfolio(replace(req, readings=req.readings[:-1] + (last,)),
                                    (F(1, 2), F(1, 2)), journal=journal)
        self.assertEqual(journal["completed_rows"], 64)
        self.assertEqual(len(journal["completed_batches"]), 1)
        self.assertEqual(journal["completed_batches"][0]["centered_sums"], (F(0), F(0)))
        self.assertEqual(journal["active_batch"]["completed_rows"], 0)
        self.assertIn("result", journal["active_batch"]["operations"][-1])
        self.assertIn("fraction bit cap", journal["first_error"]["message"])
        CASES.append({"status": journal["status"], "rows": 64,
                      "checked_operations": journal["arithmetic_total"],
                      "batch_count": 1, "first_error": journal["first_error"]})

    def test_nonempty_journal_is_not_overwritten(self):
        journal = {"original": ("retained", 1)}
        with self.assertRaises(EnvelopeError):
            bound_uniform_portfolio(None, (), journal=journal)
        self.assertEqual(journal, {"original": ("retained", 1)})
