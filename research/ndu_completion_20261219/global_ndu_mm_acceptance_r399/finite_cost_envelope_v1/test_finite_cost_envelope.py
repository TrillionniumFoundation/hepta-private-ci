"""Functional regression cases; these are not physical model evaluations."""

from dataclasses import replace
from decimal import Decimal, localcontext
from fractions import Fraction as F
from itertools import product
import unittest

from finite_cost_envelope import (
    AttemptInterval, Candidate, EnvelopeError, EnvelopeRequest, enclose_candidates,
)


def candidate(name, intervals):
    return Candidate(name, tuple(AttemptInterval(
        name + ":" + str(index), "evidence:" + name + ":" + str(index), low, high)
        for index, (low, high) in enumerate(intervals)))


def request(candidates, **changes):
    base = EnvelopeRequest(
        law_id="synthetic-functional-law", policy_class_id="frozen-functional-class",
        beta=F(1), delta=F(1), support_low=F(-1), support_high=F(0),
        fixed_n=len(candidates[0].attempts), statistical_alpha=F(1, 100),
        interval_failure_budget=F(0), confidence_exponent=10,
        confidence_radius=F(3), root_precision_bits=32,
        candidates=tuple(candidates), selected_policy_id=candidates[0].policy_id)
    return replace(base, **changes)


class EnvelopeTests(unittest.TestCase):
    def evaluate(self, req):
        journal = {}
        self.assertIs(enclose_candidates(req, journal=journal), journal)
        self.assertEqual(journal["status"], "CONDITIONAL_ENCLOSURES_COMPLETE")
        self.assertFalse(journal["physical_law_admitted"])
        self.assertFalse(journal["paid_cost_admitted"])
        self.assertFalse(journal["physical_information_admitted"])
        self.assertEqual(journal["root_calls"], 1 + 2 * len(req.candidates))
        self.assertLessEqual(journal["checked_operations"],
                             64 + len(req.candidates) * (10 * req.fixed_n + 64))
        return journal

    def refuse(self, req, message):
        journal = {}
        with self.assertRaisesRegex(EnvelopeError, message):
            enclose_candidates(req, journal=journal)
        self.assertEqual(journal["status"], "FAILED_PREFIX_RETAINED")
        self.assertNotIn("regret_upper", journal)
        self.assertIn("first_error", journal)
        return journal

    def test_constant_support_is_exact_even_at_zero_root_precision(self):
        req = request([candidate("constant", [(F(3), F(3))] * 2)],
                      beta=F(4), support_low=F(3), support_high=F(3), root_precision_bits=0)
        result = self.evaluate(req)
        self.assertEqual(result["policy_results"][0]["population_interval"], (F(3), F(3)))
        self.assertEqual(result["statistical_error_upper"], 0)
        self.assertEqual(result["regret_upper"], 0)

    def test_published_two_attempt_interval_example_and_directed_roots(self):
        req = request([candidate("paper", [(F(-1), F(-1, 2)), (F(-1, 2), F(0))])])
        row = self.evaluate(req)["policy_results"][0]
        lo, hi = row["empirical_lower_endpoint"], row["empirical_upper_endpoint"]
        self.assertEqual((lo["mean"], hi["mean"]), (F(-3, 4), F(-1, 4)))
        for endpoint in (lo, hi):
            self.assertEqual(endpoint["variance"], F(1, 16))
            a, b = endpoint["root_interval"]
            self.assertLessEqual(a * a, F(17, 16))
            self.assertGreaterEqual(b * b, F(17, 16))
            self.assertLessEqual(b - a, F(1, 1 << 32))
        width = hi["ndu_interval"][1] - lo["ndu_interval"][0]
        self.assertGreaterEqual(width, F(1, 2))
        self.assertLessEqual(width, F(1, 2) + F(1, 1 << 32))

    def test_complete_candidate_comparison_accounts_for_bad_selection(self):
        policies = [candidate("good", [(F(0), F(0))] * 256),
                    candidate("bad", [(F(-1), F(-1))] * 256)]
        req = request(policies, beta=F(0), statistical_alpha=F(1, 2),
                      confidence_exponent=4, confidence_radius=F(1, 8), selected_policy_id="bad")
        bad = self.evaluate(req)
        good = self.evaluate(replace(req, selected_policy_id="good"))
        self.assertEqual(bad["lower_bound_winner_id"], "good")
        self.assertEqual(bad["regret_upper"], 1)
        self.assertEqual(good["regret_upper"], F(1, 8))

    def test_grid_interior_values_are_enclosed_by_empirical_endpoint_bounds(self):
        intervals = [(F(-1), F(-1, 3)), (F(-2, 3), F(0)), (F(-1, 3), F(0))]
        req = request([candidate("box", intervals)], beta=F(1, 2), delta=F(3, 5))
        row = self.evaluate(req)["policy_results"][0]
        with localcontext() as context:
            context.prec = 90
            def decimal(value):
                return Decimal(value.numerator) / Decimal(value.denominator)
            outer_low = decimal(row["empirical_lower_endpoint"]["ndu_interval"][0])
            outer_high = decimal(row["empirical_upper_endpoint"]["ndu_interval"][1])
            for values in product(*[(a, (a + b) / 2, b) for a, b in intervals]):
                mean = sum(values) / len(values)
                variance = sum((value - mean) ** 2 for value in values) / len(values)
                objective = decimal(mean) - decimal(req.beta * req.delta) * (
                    (Decimal(1) + decimal(variance / req.delta)).sqrt() - Decimal(1))
                self.assertLessEqual(outer_low, objective)
                self.assertGreaterEqual(outer_high, objective)

    def test_missing_cost_bound_is_refused_without_zero_imputation(self):
        req = request([candidate("missing", [(None, F(0))])])
        result = self.refuse(req, "exact Fraction")
        self.assertEqual(result["policy_results"], [])

    def test_incomplete_attempt_denominator_is_refused(self):
        req = request([candidate("short", [(F(-1), F(0))])], fixed_n=2)
        self.refuse(req, "incomplete attempt denominator")

    def test_duplicate_attempt_identifier_is_refused(self):
        item = AttemptInterval("same", "bill:one", F(-1), F(0))
        self.refuse(request([Candidate("duplicate", (item, item))]), "duplicate original attempt")

    def test_monotonicity_domain_violation_is_refused(self):
        self.refuse(request([candidate("domain", [(F(-1), F(0))])], beta=F(2)), "exceeds one")

    def test_statistical_class_and_radius_witnesses_are_both_checked(self):
        req = request([candidate("confidence", [(F(-1), F(0))])])
        self.refuse(replace(req, confidence_exponent=1), "complete candidate class")
        self.refuse(replace(req, confidence_radius=F(1, 8)), "exponent witness")

    def test_booleans_and_float_parameters_do_not_satisfy_exact_contract(self):
        req = request([candidate("types", [(F(-1), F(0))])])
        self.refuse(replace(req, fixed_n=True), "fixed_n outside cap")
        self.refuse(replace(req, beta=0.5), "exact Fraction")

    def test_joint_budget_and_unevaluated_selection_are_refused(self):
        req = request([candidate("one", [(F(-1), F(0))])])
        self.refuse(replace(req, interval_failure_budget=F(99, 100)), "joint failure budget")
        self.refuse(replace(req, selected_policy_id="unseen"), "not completely evaluated")

    def test_intermediate_fraction_overflow_retains_original_failed_operation(self):
        req = request([candidate("overflow", [(F(0), F(0))])],
                      support_low=F(0), support_high=F(1 << 130), beta=F(0))
        journal = self.refuse(req, "fraction bit cap")
        failed = journal["operations"][-1]
        self.assertEqual(failed["operation"], "mul")
        self.assertEqual(failed["result"], F(1 << 260))
        self.assertEqual(journal["policy_results"], [])

    def test_existing_journal_is_never_reused_or_relabelled(self):
        journal = {"original": "retain"}
        req = request([candidate("one", [(F(-1), F(0))])])
        with self.assertRaisesRegex(EnvelopeError, "fresh empty journal"):
            enclose_candidates(req, journal=journal)
        self.assertEqual(journal, {"original": "retain"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
