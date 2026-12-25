"""Exact many-to-one output lift oracles for the frozen terminal adapter.

The lift is an independently constructed fixture, not a new production API.
"""
from decimal import Decimal
from fractions import Fraction as F
from pathlib import Path
import io
import json
import platform
import sys
import time
import unittest

from finite_cell_bridge import terminal_bridge, UnreachableTerminalSupport
from independent_finite_cell_tests import (
    fixture_dense, path_law, terminal_mass, logarithmic_form,
    kl_terms, decimal_log_sum, source_identity, FROZEN_CORE_GIT_SHA,
)

OBSERVATIONS = {}


class ObservableLiftOracles(unittest.TestCase):
    def setup_lift(self, desired):
        kernels = fixture_dense(4, 4)
        reference = path_law(kernels, 2, 4)
        r = terminal_mass(reference, 4)
        labels = (0, 0, 1, 1)
        output_reference = tuple(sum(r[j] for j in range(4) if labels[j] == label)
                                 for label in range(2))
        lifted = tuple(r[j]*desired[labels[j]]/output_reference[labels[j]]
                       for j in range(4))
        answer = terminal_bridge(kernels, 2, lifted,
                                 coordinate_contract="known-output-map/0,0,1,1")
        law = path_law(answer.controlled_kernels, 2, 4)
        return kernels, reference, r, labels, output_reference, lifted, answer, law

    def test_many_to_one_target_law_and_fiber_ambiguity(self):
        desired = (F(2,5), F(3,5))
        kernels, reference, r, labels, p, lifted, answer, law = self.setup_lift(desired)
        self.assertEqual(sum(lifted), 1)
        for path, mass in reference.items():
            self.assertEqual(law[path], mass*desired[labels[path[-1]]]/p[labels[path[-1]]])
        self.assertEqual(tuple(sum(lifted[j] for j in range(4) if labels[j] == label)
                               for label in range(2)), desired)
        for label in range(2):
            indices = [j for j in range(4) if labels[j] == label]
            for j in indices:
                self.assertEqual(lifted[j]/desired[label], r[j]/p[label])
        output_terms = tuple((desired[j], desired[j]/p[j]) for j in range(2))
        self.assertEqual(logarithmic_form(kl_terms(law, reference)),
                         logarithmic_form(output_terms))
        # Another parameter-terminal law has the same observable law.
        epsilon = min(lifted[0], lifted[1])/4
        alternate = list(lifted)
        alternate[0] += epsilon
        alternate[1] -= epsilon
        self.assertNotEqual(tuple(alternate), lifted)
        self.assertEqual(tuple(sum(alternate[j] for j in range(4) if labels[j] == label)
                               for label in range(2)), desired)
        other = terminal_bridge(kernels, 2, alternate, coordinate_contract="same-output-map")
        other_law = path_law(other.controlled_kernels, 2, 4)
        gap = kl_terms(other_law, reference) + tuple((-w, z) for w, z in answer.kl_terms)
        fiber_gap = tuple((a, a/b) for a, b in zip(alternate, lifted) if a)
        self.assertEqual(logarithmic_form(gap), logarithmic_form(fiber_gap))
        self.assertGreater(decimal_log_sum(fiber_gap), 0)
        OBSERVATIONS["many_to_one"] = {
            "labels": list(labels), "reference_terminal": list(map(str, r)),
            "reference_output": list(map(str, p)), "requested_output": list(map(str, desired)),
            "canonical_terminal_lift": list(map(str, lifted)),
            "different_same_output_terminal_law": list(map(str, alternate)),
            "fiber_transfer": str(epsilon),
            "output_and_parameter_path_KL_identical_exact": True,
            "within_fiber_reference_conditionals_preserved_exact": True,
            "alternate_KL_gap_decimal_display": str(decimal_log_sum(fiber_gap)),
            "all_paths_checked": len(reference),
        }

    def test_hard_output_conditions_on_event_not_one_parameter_state(self):
        desired = (F(1), F(0))
        _, reference, r, labels, p, lifted, answer, law = self.setup_lift(desired)
        self.assertGreater(lifted[0], 0)
        self.assertGreater(lifted[1], 0)
        self.assertEqual(lifted[2:], (F(0), F(0)))
        self.assertEqual(lifted[0]+lifted[1], 1)
        for path, mass in reference.items():
            self.assertEqual(law[path], mass/p[0] if labels[path[-1]] == 0 else 0)
        self.assertEqual(logarithmic_form(answer.kl_terms),
                         logarithmic_form(((F(1), 1/p[0]),)))
        self.assertTrue(Decimal(answer.as_dict()["kl_decimal_display"]).is_finite())
        OBSERVATIONS["hard_output"] = {
            "output_event": 0, "reference_event_probability": str(p[0]),
            "two_remaining_parameter_states": [str(lifted[0]), str(lifted[1])],
            "minimum_path_KL_exact_expression": "-log("+str(p[0])+")",
            "all_paths_checked": len(reference),
            "parameter_identification_claimed": False,
        }

    def test_reference_impossible_output_has_no_absolute_continuous_lift(self):
        identity = (((F(1), F(0), F(0)),
                     (F(0), F(1), F(0)),
                     (F(0), F(0), F(1))),)
        labels = (0, 0, 1)
        reference = path_law(identity, 0, 3)
        r = terminal_mass(reference, 3)
        p = tuple(sum(r[j] for j in range(3) if labels[j] == label)
                  for label in range(2))
        self.assertEqual(p, (F(1), F(0)))
        # The desired output 1 has only terminal state 2, with reference mass 0.
        with self.assertRaises(UnreachableTerminalSupport):
            terminal_bridge(identity, 0, (0, 0, 1), coordinate_contract="output-support")
        OBSERVATIONS["unreachable_output"] = {
            "reference_output": list(map(str, p)),
            "requested_output": ["0", "1"],
            "rejected_before_any_probability_division": True,
        }


def main():
    here = Path(__file__).resolve().parent
    receipt_path = here/"FINITE_CELL_OBSERVABLE_RECEIPT.attempt1.json"
    if receipt_path.exists():
        raise RuntimeError("refusing to overwrite prior observable receipt")
    names = ("finite_cell_bridge.py", "independent_finite_cell_tests.py",
             Path(__file__).name)
    before = {name: source_identity(here/name) for name in names}
    if before["finite_cell_bridge.py"]["git_blob_sha"] != FROZEN_CORE_GIT_SHA:
        raise RuntimeError("unexpected core source")
    output = io.StringIO()
    begin = time.perf_counter()
    result = unittest.TextTestRunner(stream=output, verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(ObservableLiftOracles))
    elapsed = time.perf_counter()-begin
    after = {name: source_identity(here/name) for name in names}
    receipt = {
        "schema": "hepta.terminal-observable-lift.independent-oracle.v1",
        "attempt": 1, "tests_run": result.testsRun,
        "failures": len(result.failures), "errors": len(result.errors),
        "skipped": len(result.skipped), "successful": result.wasSuccessful(),
        "elapsed_seconds": elapsed, "python": sys.version, "platform": platform.platform(),
        "source_before": before, "source_after": after, "sources_unchanged": before == after,
        "fixture_lift_only_no_new_production_observation_API": True,
        "probabilities_and_symbolic_logarithmic_identities_exact": True,
        "decimal_diagnostics_are_interval_bounds": False,
        "physical_decentralization_or_LLM_training_test": False,
        "metrics": OBSERVATIONS, "unittest_output": output.getvalue(),
        "failure_details": [{"test": str(t), "traceback": e} for t,e in result.failures],
        "error_details": [{"test": str(t), "traceback": e} for t,e in result.errors],
    }
    receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2)+"\n")
    print(output.getvalue(), end="")
    print(json.dumps({"tests_run": result.testsRun, "successful": result.wasSuccessful(),
                      "elapsed_seconds": elapsed, "receipt": str(receipt_path)}))
    return 0 if result.wasSuccessful() and before == after else 1


if __name__ == "__main__":
    raise SystemExit(main())
