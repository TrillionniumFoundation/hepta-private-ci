"""Functional checks for the finite-law continuous portfolio bound, not model trials."""

from dataclasses import replace
from decimal import Decimal, localcontext
from fractions import Fraction as Q
import unittest

from affine_simplex import AffineSimplexRequest, Scenario, bound_affine_simplex
from finite_cost_envelope import EnvelopeError


def fixture(weights=(Q(7, 8), Q(1, 8)), **changes):
    request = AffineSimplexRequest(
        "paired-two-scenario-v1", Q(1), Q(1, 16), weights,
        tuple(Scenario(str(z), Q(1, 2), Q(0),
                       (Q(19, 40) + Q(z, 4), Q(2, 5) - Q(z, 4)))
              for z in (-1, 1)), exact_risk_root=Q(5, 4))
    return replace(request, **changes)


def decimal(q):
    return Decimal(q.numerator) / Decimal(q.denominator)


def independent_decimal_value(request, weights):
    values = [decimal(row.offset) + sum(
        decimal(w) * decimal(r) for w, r in zip(weights, row.returns))
        for row in request.scenarios]
    mean = sum(decimal(row.probability) * y
               for row, y in zip(request.scenarios, values))
    variance = sum(decimal(row.probability) * (y - mean) ** 2
                   for row, y in zip(request.scenarios, values))
    return mean - decimal(request.beta * request.delta) * (
        (1 + variance / decimal(request.delta)).sqrt() - 1)


class AffineSimplexTests(unittest.TestCase):
    def solve(self, request):
        journal = {}
        result = bound_affine_simplex(request, journal=journal)
        self.assertIs(result, journal)
        self.assertFalse(result["physical_law_admitted"])
        self.assertFalse(result["physical_affine_execution_admitted"])
        return result

    def test_exact_continuous_optimum(self):
        result = self.solve(fixture())
        self.assertEqual([x["payoff"] for x in result["scenario_results"]],
                         [Q(89, 320), Q(209, 320)])
        self.assertEqual(result["mean"], Q(149, 320))
        self.assertEqual(result["variance"], Q(9, 256))
        self.assertEqual(result["ndu_interval"], (Q(9, 20), Q(9, 20)))
        self.assertEqual(result["gradient_intervals"], ((Q(7, 16), Q(7, 16)),) * 2)
        self.assertEqual(result["regret_upper"], 0)
        self.assertEqual(result["optimum_ndu_interval"], (Q(9, 20), Q(9, 20)))
        self.assertTrue(result["exact_optimality"])

    def test_menu_endpoint_has_positive_continuous_gap(self):
        result = self.solve(fixture((Q(1), Q(0)), exact_risk_root=None))
        with localcontext() as context:
            context.prec = 90
            exact_gap = (5 * Decimal(2).sqrt() - 7) / 80
            self.assertGreater(exact_gap, 0)
            self.assertGreaterEqual(decimal(result["regret_upper"]), exact_gap)
            self.assertGreater(decimal(result["ndu_interval"][0]), decimal(Q(7, 16)))
            self.assertGreaterEqual(decimal(result["optimum_ndu_interval"][1]), decimal(Q(9, 20)))

    def test_random_shared_cost_changes_the_optimal_weights(self):
        rows = tuple(Scenario(str(z), Q(1, 2), Q(z, 2),
                              (Q(z, 2), Q(-z, 2))) for z in (-1, 1))
        request = AffineSimplexRequest("shared-offset", Q(1), Q(1, 4),
                                      (Q(1, 2), Q(1, 2)), rows)
        middle = self.solve(request)
        self.assertEqual(middle["variance"], Q(1, 4))
        self.assertEqual(middle["covariance_with_payoff"], (Q(1, 4), Q(-1, 4)))
        self.assertLess(middle["gradient_intervals"][0][1], 0)
        self.assertGreater(middle["gradient_intervals"][1][0], 0)
        optimum = self.solve(replace(request, weights=(Q(0), Q(1))))
        self.assertEqual(optimum["variance"], 0)
        self.assertEqual(optimum["ndu_interval"], (Q(0), Q(0)))
        self.assertEqual(optimum["regret_upper"], 0)

    def test_random_selection_is_a_different_law(self):
        rows = tuple(Scenario(str(z), Q(1, 2), Q(0),
                              (Q(1, 2) + Q(z, 2), Q(1, 2) - Q(z, 2)))
                     for z in (-1, 1))
        blend = self.solve(AffineSimplexRequest(
            "simultaneous", Q(1), Q(1, 16), (Q(1, 2), Q(1, 2)), rows))
        selected = self.solve(AffineSimplexRequest(
            "independent-selection", Q(1), Q(1, 16), (Q(1),),
            (Scenario("zero", Q(1, 2), Q(0), (Q(0),)),
             Scenario("one", Q(1, 2), Q(0), (Q(1),)))))
        self.assertEqual(blend["variance"], 0)
        self.assertEqual(selected["variance"], Q(1, 4))
        self.assertLess(selected["ndu_interval"][1], blend["ndu_interval"][0])

    def test_signed_gradient_intervals_cover_continuous_grid(self):
        request = fixture((Q(2, 3), Q(1, 3)), exact_risk_root=None, root_precision_bits=3)
        result = self.solve(request)
        with localcontext() as context:
            context.prec = 90
            value = independent_decimal_value(request, request.weights)
            low, high = result["ndu_interval"]
            self.assertLessEqual(decimal(low), value)
            self.assertGreaterEqual(decimal(high), value)
            root = (1 + decimal(result["variance"] / request.delta)).sqrt()
            for mu, cov, (lower, upper) in zip(result["returns_mean"],
                    result["covariance_with_payoff"], result["gradient_intervals"]):
                exact = decimal(mu) - decimal(request.beta * cov) / root
                self.assertLessEqual(decimal(lower), exact)
                self.assertGreaterEqual(decimal(upper), exact)
            for i in range(65):
                candidate = independent_decimal_value(request, (Q(i, 64), Q(64 - i, 64)))
                self.assertLessEqual(candidate - value, decimal(result["regret_upper"]))

    def test_zero_risk_is_exact_linear_objective(self):
        result = self.solve(fixture((Q(1, 2), Q(1, 2)),
                                    beta=Q(0), exact_risk_root=None))
        self.assertEqual(result["regret_upper"], Q(3, 80))
        self.assertEqual(result["optimum_ndu_interval"][1], Q(19, 40))
        self.assertIsNone(result["root_interval"])

    def test_singular_constant_law_has_zero_gap(self):
        request = AffineSimplexRequest("constant", Q(100), Q(1, 10),
            (Q(1, 3), Q(2, 3)), (Scenario("only", Q(1), Q(-7), (Q(2), Q(2))),))
        result = self.solve(request)
        self.assertEqual(result["ndu_interval"], (Q(-5), Q(-5)))
        self.assertTrue(result["exact_optimality"])

    def test_non_dyadic_exact_root_witness(self):
        request = AffineSimplexRequest("root-five-thirds", Q(1), Q(1), (Q(1),),
            tuple(Scenario(str(z), Q(1, 2), Q(0), (Q(4 * z, 3),)) for z in (-1, 1)),
            exact_risk_root=Q(5, 3))
        self.assertEqual(self.solve(request)["ndu_interval"], (Q(-2, 3), Q(-2, 3)))

    def test_invalid_law_and_witness_are_rejected(self):
        row = fixture().scenarios[0]
        bad = (fixture(weights=(Q(1), Q(1))), fixture(weights=(Q(-1), Q(2))),
               fixture(beta=1.0), fixture(delta=Q(0)), fixture(root_precision_bits=True),
               fixture(scenarios=(row, row)), fixture(scenarios=(row,)),
               fixture(scenarios=(replace(row, probability=Q(0)), fixture().scenarios[1])),
               fixture(scenarios=(replace(row, returns=(Q(1),)), fixture().scenarios[1])),
               fixture(exact_risk_root=Q(3, 2)), fixture(weights=(Q(1),) * 17))
        for request in bad:
            journal = {}
            with self.subTest(request=request), self.assertRaises(EnvelopeError):
                bound_affine_simplex(request, journal=journal)
            self.assertEqual(journal["status"], "FAILED_PREFIX_RETAINED")
            self.assertIn("first_error", journal)

    def test_intermediate_overflow_retains_completed_prefix(self):
        huge = Q(2 ** 128)
        request = AffineSimplexRequest("overflow", Q(1), Q(1), (Q(1),),
                                      (Scenario("one", Q(1), huge, (Q(0),)),))
        journal = {}
        with self.assertRaises(EnvelopeError):
            bound_affine_simplex(request, journal=journal)
        self.assertEqual(journal["status"], "FAILED_PREFIX_RETAINED")
        self.assertGreater(journal["checked_operations"], 0)
        self.assertEqual(journal["operations"][-1]["result"], huge * huge)
        self.assertNotIn("regret_upper", journal)

    def test_nonempty_journal_is_not_overwritten(self):
        journal = {"previous": 1}
        with self.assertRaises(EnvelopeError):
            bound_affine_simplex(fixture(), journal=journal)
        self.assertEqual(journal, {"previous": 1})


if __name__ == "__main__":
    unittest.main(verbosity=2)
