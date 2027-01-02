"""New line-search regressions; the old affine checker menu is not run."""

from dataclasses import replace
from fractions import Fraction as Q
import unittest

from affine_simplex import Scenario
from affine_line_search import AffineLineSearchRequest, search_affine_line
from finite_cost_envelope import EnvelopeError


def exact_request(reverse=False):
    rows = tuple(Scenario(str(z), Q(1, 2), Q(0),
                          (Q(19, 40) + Q(z, 4), Q(2, 5) - Q(z, 4)))
                 for z in (-1, 1))
    start, end = (Q(0), Q(1)), (Q(1), Q(0))
    if reverse:
        start, end = end, start
    return AffineLineSearchRequest(
        "line-exact-two-scenario", Q(1), Q(1, 16), start, end, rows, 3, 4)


def two_rows(name, offset, first, second, beta=Q(1), delta=Q(1)):
    rows = tuple(Scenario(str(z), Q(1, 2), offset(z), (first(z), second(z)))
                 for z in (-1, 1))
    return AffineLineSearchRequest(
        name, beta, delta, (Q(1), Q(0)), (Q(0), Q(1)), rows)


def check_reference(case, result, record):
    """Independent centered-sample formulas and square inequalities; no sqrt calls."""
    request = result["request"]
    weights = result["selected_weights"]
    payoffs = tuple(row.offset + sum(w * value for w, value in zip(weights, row.returns))
                    for row in request.scenarios)
    probabilities = tuple(row.probability for row in request.scenarios)
    mean = sum(p * y for p, y in zip(probabilities, payoffs))
    variance = sum(p * (y - mean) ** 2 for p, y in zip(probabilities, payoffs))
    returns_mean = tuple(sum(row.probability * row.returns[i] for row in request.scenarios)
                         for i in range(len(weights)))
    covariance = tuple(sum(row.probability * (row.returns[i] - returns_mean[i]) * (y - mean)
                           for row, y in zip(request.scenarios, payoffs))
                       for i in range(len(weights)))
    reference = {"payoffs": payoffs, "mean": mean, "variance": variance,
                 "returns_mean": returns_mean, "covariance": covariance}
    record["independent_reference"] = reference
    checked = result["checker_journal"]
    case.assertEqual(checked["mean"], mean)
    case.assertEqual(checked["variance"], variance)
    case.assertEqual(checked["returns_mean"], returns_mean)
    case.assertEqual(checked["covariance_with_payoff"], covariance)
    case.assertEqual(tuple(row["payoff"] for row in checked["scenario_results"]), payoffs)
    case.assertEqual(sum(weights), 1)
    case.assertTrue(all(w >= 0 for w in weights))
    x = result["choice"]["selected_x"]
    case.assertEqual(weights, tuple(a + x * (b - a) for a, b in
                                    zip(request.start_weights, request.end_weights)))
    if request.beta == 0:
        case.assertIsNone(checked["root_interval"])
        case.assertEqual(checked["ndu_interval"], (mean, mean))
    else:
        low, high = checked["root_interval"]
        radicand = 1 + variance / request.delta
        reference["risk_square_witness"] = (low * low, radicand, high * high)
        case.assertGreaterEqual(low, 1)
        case.assertLessEqual(low * low, radicand)
        case.assertGreaterEqual(high * high, radicand)
        case.assertLessEqual(high - low, Q(1, 1 << request.risk_precision_bits))
        expected_interval = (mean - request.beta * request.delta * (high - 1),
                             mean - request.beta * request.delta * (low - 1))
        case.assertEqual(checked["ndu_interval"], expected_interval)
        expected_gradients = tuple(
            (mu - max(request.beta * cov / low, request.beta * cov / high),
             mu - min(request.beta * cov / low, request.beta * cov / high))
            for mu, cov in zip(returns_mean, covariance))
        case.assertEqual(checked["gradient_intervals"], expected_gradients)
    step_roots = result["choice"]["step_root_interval"]
    if step_roots is not None:
        radicand = result["coefficients"]["root_radicand"]
        low, high = step_roots
        reference["step_square_witness"] = (low * low, radicand, high * high)
        case.assertLessEqual(low * low, radicand)
        case.assertGreaterEqual(high * high, radicand)
        case.assertLessEqual(high - low, Q(1, 1 << request.step_precision_bits))
    case.assertGreaterEqual(result["simplex_regret_upper"], 0)
    case.assertGreaterEqual(result["choice"]["line_regret_upper"], 0)
    case.assertEqual(result["line_optimum_ndu_upper"],
                     checked["ndu_interval"][1] + result["choice"]["line_regret_upper"])
    case.assertTrue(result["nondecrease_from_start"])
    for field in ("physical_law_admitted", "paid_cost_admitted",
                  "physical_affine_execution_admitted"):
        case.assertIs(result[field], False)


class AffineLineSearchTests(unittest.TestCase):
    report = None

    def call(self, request, expected_error=None):
        record = {"case": self._testMethodName, "request": request, "journal": {},
                  "entered": True, "returned": False, "error": None}
        self.report["calls"].append(record)
        self.report["calls_entered"] += 1
        try:
            result = search_affine_line(request, journal=record["journal"])
        except BaseException as error:
            record["error"] = {"type": type(error).__name__, "message": str(error)}
            if expected_error is None or type(error) is not EnvelopeError:
                raise
            self.assertEqual(str(error), expected_error)
            self.assertEqual(record["journal"]["status"], "FAILED_PREFIX_RETAINED")
            self.assertEqual(record["journal"]["first_error"], record["error"])
            self.report["expected_refusals"] += 1
            return record["journal"]
        record["returned"] = True
        record["returned_original_journal"] = result is record["journal"]
        self.report["calls_returned"] += 1
        self.assertIsNone(expected_error, "expected refusal instead returned")
        self.assertIs(result, record["journal"])
        self.assertEqual(result["status"], "CONDITIONAL_MONOTONE_LINE_SEARCH_COMPLETE")
        self.assertIsNone(result["first_error"])
        check_reference(self, result, record)
        self.report["references_completed"] += 1
        return result

    def test_01_exact_positive_mean(self):
        result = self.call(exact_request())
        self.assertEqual(result["choice"]["selected_x"], Q(7, 8))
        self.assertEqual(result["choice"]["step_root_interval"], (Q(3, 8), Q(3, 8)))
        self.assertEqual(result["selected_weights"], (Q(7, 8), Q(1, 8)))
        self.assertEqual(result["selected_ndu_interval"], (Q(9, 20), Q(9, 20)))
        self.assertEqual(result["simplex_regret_upper"], 0)
        self.assertEqual(result["choice"]["line_regret_upper"], 0)
        self.assertEqual(result["total_checked_operations"], 144)

    def test_02_exact_negative_mean(self):
        result = self.call(exact_request(reverse=True))
        self.assertEqual(result["choice"]["selected_x"], Q(1, 8))
        self.assertEqual(result["selected_weights"], (Q(7, 8), Q(1, 8)))
        self.assertEqual(result["selected_ndu_interval"], (Q(9, 20), Q(9, 20)))
        self.assertEqual(result["simplex_regret_upper"], 0)
        self.assertEqual(result["total_checked_operations"], 144)

    def test_03_random_common_cost(self):
        request = two_rows("common-random-cost", lambda z: Q(z - 1, 2),
                           lambda z: Q(z, 2), lambda z: Q(-z, 2), delta=Q(1, 4))
        result = self.call(request)
        self.assertEqual(result["derived_moments"]["k"], Q(-1))
        self.assertEqual(result["coefficients"]["x0"], Q(1))
        self.assertEqual(result["choice"]["selected_x"], 1)
        self.assertEqual(result["selected_ndu_interval"], (Q(-1, 2), Q(-1, 2)))
        self.assertEqual(result["simplex_regret_upper"], 0)
        self.assertEqual(result["total_checked_operations"], 132)

    def test_04_beta_zero(self):
        request = two_rows("zero-beta", lambda z: Q(0),
                           lambda z: Q(0), lambda z: Q(1 + z), beta=Q(0))
        result = self.call(request)
        self.assertEqual(result["choice"]["selected_x"], 1)
        self.assertEqual(result["selected_ndu_interval"], (Q(1), Q(1)))
        self.assertEqual(result["total_root_calls"], 0)
        self.assertEqual(result["total_checked_operations"], 103)

    def test_05_zero_direction_variance(self):
        request = two_rows("constant-direction", lambda z: Q(z, 2),
                           lambda z: Q(0), lambda z: Q(1))
        result = self.call(request)
        self.assertEqual((result["derived_moments"]["v"], result["derived_moments"]["k"]),
                         (Q(0), Q(0)))
        self.assertEqual(result["choice"]["selected_x"], 1)
        self.assertEqual(result["simplex_regret_upper"], 0)
        self.assertEqual(result["total_checked_operations"], 123)

    def test_06_B_zero(self):
        request = two_rows("B-zero", lambda z: Q(0), lambda z: Q(0), lambda z: Q(1 + z))
        result = self.call(request)
        self.assertEqual(result["coefficients"]["B"], 0)
        self.assertEqual(result["choice"]["branch"], "MONOTONE_POSITIVE")
        self.assertEqual(result["choice"]["selected_x"], 1)
        self.assertEqual(result["total_checked_operations"], 132)

    def test_07_B_negative(self):
        request = two_rows("B-negative", lambda z: Q(0),
                           lambda z: Q(0), lambda z: Q(-2 + z))
        result = self.call(request)
        self.assertEqual(result["coefficients"]["B"], Q(-3))
        self.assertEqual(result["choice"]["branch"], "MONOTONE_NEGATIVE")
        self.assertEqual(result["choice"]["selected_x"], 0)
        self.assertEqual(result["selected_ndu_interval"], (Q(0), Q(0)))
        self.assertEqual(result["total_checked_operations"], 132)

    def test_08_zero_mean_interior(self):
        request = two_rows("zero-mean-interior", lambda z: Q(0),
                           lambda z: Q(z), lambda z: Q(-z))
        result = self.call(request)
        self.assertEqual(result["choice"]["selected_x"], Q(1, 2))
        self.assertIsNone(result["choice"]["step_root_interval"])
        self.assertEqual(result["selected_ndu_interval"], (Q(0), Q(0)))
        self.assertEqual(result["simplex_regret_upper"], 0)
        self.assertEqual(result["total_checked_operations"], 132)

    def test_09_non_dyadic_optimum(self):
        request = two_rows("nondyadic-optimum", lambda z: Q(0),
                           lambda z: Q(-11, 20), lambda z: Q(z - 1, 2),
                           beta=Q(1, 2), delta=Q(1, 8))
        result = self.call(replace(request, step_precision_bits=4))
        self.assertEqual(result["coefficients"]["root_radicand"], Q(4, 17))
        self.assertEqual(result["choice"]["optimal_x_interval"], (Q(7, 16), Q(1, 2)))
        self.assertEqual(result["choice"]["selected_x"], Q(7, 16))
        self.assertEqual(result["choice"]["line_regret_upper"], Q(1, 4096))
        self.assertEqual(result["selected_weights"], (Q(9, 16), Q(7, 16)))
        self.assertGreater(result["selected_ndu_interval"][0], Q(-11, 20))
        self.assertGreater(result["simplex_regret_upper"], 0)
        self.assertEqual(result["total_checked_operations"], 144)

    def test_10_non_dyadic_negative_mean(self):
        request = two_rows("nondyadic-reverse", lambda z: Q(0),
                           lambda z: Q(-11, 20), lambda z: Q(z - 1, 2),
                           beta=Q(1, 2), delta=Q(1, 8))
        request = replace(request, start_weights=request.end_weights,
                          end_weights=request.start_weights, step_precision_bits=4)
        result = self.call(request)
        self.assertEqual(result["coefficients"]["x0"], Q(1))
        self.assertEqual(result["coefficients"]["root_radicand"], Q(4, 17))
        self.assertEqual(result["choice"]["optimal_x_interval"], (Q(1, 2), Q(9, 16)))
        self.assertEqual(result["choice"]["selected_x"], Q(1, 2))
        self.assertEqual(result["choice"]["line_regret_upper"], Q(1, 4096))
        self.assertEqual(result["selected_weights"], (Q(1, 2), Q(1, 2)))
        self.assertEqual(result["total_checked_operations"], 144)

    def test_11_clip_outside_unconstrained_root(self):
        request = two_rows("clipped-root", lambda z: Q(0),
                           lambda z: Q(2 * z), lambda z: Q(z))
        result = self.call(request)
        self.assertEqual(result["coefficients"]["x0"], Q(2))
        self.assertEqual(result["choice"]["optimal_x_interval"], (Q(1), Q(1)))
        self.assertEqual(result["choice"]["selected_x"], 1)
        self.assertEqual(result["choice"]["line_regret_upper"], 0)
        self.assertEqual(result["total_checked_operations"], 132)

    def test_12_line_optimum_is_not_full_simplex_optimum(self):
        request = two_rows("constant-line", lambda z: Q(z),
                           lambda z: Q(0), lambda z: Q(1))
        result = self.call(replace(request, end_weights=request.start_weights))
        self.assertEqual(result["choice"]["selected_x"], 0)
        self.assertEqual(result["choice"]["line_regret_upper"], 0)
        self.assertEqual(result["simplex_regret_upper"], 1)
        self.assertEqual(result["total_checked_operations"], 123)

    def test_13_float_parameter_refused(self):
        result = self.call(replace(exact_request(), beta=0.5),
                           "beta must be an exact Fraction")
        self.assertEqual(result["total_checked_operations"], 0)

    def test_14_boolean_precision_refused(self):
        result = self.call(replace(exact_request(), step_precision_bits=True),
                           "invalid step root precision")
        self.assertEqual(result["total_checked_operations"], 0)

    def test_15_late_raw_second_moment_bit_refusal(self):
        request = AffineLineSearchRequest(
            "late-bit", Q(1), Q(1), (Q(1), Q(0)), (Q(0), Q(1)),
            (Scenario("one", Q(1), Q(1), (Q(0), Q(1 << 128))),))
        result = self.call(request, "arithmetic result exceeds the fraction bit cap")
        state = result["moments"]
        self.assertEqual(state["completed_rows"], 0)
        self.assertEqual(state["mean_a"], 1)
        self.assertEqual(state["mean_d"], 1 << 128)
        self.assertEqual(state["second_a"], 1)
        self.assertEqual(state["second_d"], 0)
        self.assertEqual(state["current_row"]["stage"], "MOMENTS")
        self.assertFalse(state["current_row"]["complete"])
        operation = result["line_arithmetic"]["operations"][-1]
        self.assertEqual(operation["operation"], "mul")
        self.assertEqual(operation["operands"], (Q(1 << 128), Q(1 << 128)))
        self.assertEqual(operation["result"], Q(1 << 256))
        self.assertEqual(result["total_checked_operations"], 22)
        self.assertIsNone(result["checker_journal"])


METHODS = tuple("test_" + suffix for suffix in (
    "01_exact_positive_mean", "02_exact_negative_mean", "03_random_common_cost",
    "04_beta_zero", "05_zero_direction_variance", "06_B_zero", "07_B_negative",
    "08_zero_mean_interior", "09_non_dyadic_optimum",
    "10_non_dyadic_negative_mean", "11_clip_outside_unconstrained_root",
    "12_line_optimum_is_not_full_simplex_optimum", "13_float_parameter_refused",
    "14_boolean_precision_refused", "15_late_raw_second_moment_bit_refusal"))


def make_suite(report):
    if type(report) is not dict or report:
        raise ValueError("fresh test report required")
    report.update(calls=[], calls_entered=0, calls_returned=0,
                  expected_refusals=0, references_completed=0)

    class RetainedTests(AffineLineSearchTests):
        pass

    RetainedTests.report = report
    return unittest.TestSuite(RetainedTests(method) for method in METHODS)
