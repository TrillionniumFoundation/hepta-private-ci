"""Fixed development fixtures, including the previously rejected feasible edit."""

import copy
import json
import os
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import qvi_boundary_edit as old_editor
import qvi_boundary_layer as layer
from test_qvi_boundary_edit import fixed_physics, inverse, observed_fixture, serializable
import constrained_edit as editor


def budget_fixture():
    physics = fixed_physics()
    weights = np.array([[.3, -.1, -0.], [0., 0., 0.], [0., 0., 0.]])
    bias = np.zeros(3)
    kept = np.array([[0., 0., 1.]])
    probes = np.array([inverse(physics, kept[0]) - weights @ kept[0]])
    target = np.array([2., 1., .5])
    alternative = weights.copy()
    alternative[0, 1] = 0.
    new_u = inverse(physics, target) - alternative @ target
    return {"physics": physics, "weights": weights, "bias": bias,
            "keep_inputs": probes, "keep_boundaries": kept,
            "new_input": new_u, "target_boundary": target}, alternative


class ConstrainedEditTests(unittest.TestCase):
    evidence = {}

    @classmethod
    def tearDownClass(cls):
        filename = os.environ.get("HCSN_CONSTRAINED_EDIT_EVIDENCE")
        if filename:
            with Path(filename).open("x") as stream:
                json.dump(serializable({"schema": "hcsn.qvi-constrained-edit.development.v2",
                                        "cases": cls.evidence}), stream, indent=2, allow_nan=False)
                stream.write("\n")

    def test_previously_rejected_feasible_budget_has_convex_solution(self):
        request, alternative = budget_fixture()
        before = copy.deepcopy(request)
        with self.assertRaises(old_editor.EditRejected) as old_failure:
            old_editor.edit(**request, row_sum_budget=.41)
        result = editor.edit(**request, row_sum_budget=.41)
        self.evidence["old_budget_counterexample_closed"] = {
            "request": request, "old_rejection": old_failure.exception.diagnostics,
            "old_feasible_alternative": alternative, "result": result}
        self.assertEqual(old_failure.exception.code, "candidate_exceeds_budget")
        expected = np.array([1.01 / 3., -.22 / 3., 0.])
        np.testing.assert_allclose(result["candidate_weights"][0], expected, atol=2e-10, rtol=0.)
        self.assertLessEqual(np.max(result["candidate_row_sums"]), .41)
        self.assertEqual(result["rows"][0]["status"], "budget_constrained_projection")
        self.assertLessEqual(abs(result["rows"][0]["primal_dual_gap"]), 1e-9)
        self.assertEqual(result["counts"]["qp_calls"], 1)
        self.assertEqual(result["counts"]["minimum_l1_lp_calls"], 1)
        self.assertEqual(result["counts"]["dual_lp_calls"], 1)
        self.assertEqual(result["bp_steps"], 0)
        self.assertGreater(result["counts"]["optimizer_iterations"], 0)
        for key in request:
            if key != "physics":
                np.testing.assert_array_equal(request[key], before[key])
        self.assertEqual(request["physics"], before["physics"])
        np.testing.assert_allclose(result["after_new_prediction"], request["target_boundary"], atol=1e-9, rtol=0.)

    def test_true_budget_conflict_is_reported_as_numerical_exclusion(self):
        request, _ = budget_fixture()
        with self.assertRaises(editor.EditRejected) as failure:
            editor.edit(**request, row_sum_budget=.29)
        d = failure.exception.diagnostics
        self.evidence["minimum_l1_conflict"] = {"request": request, "budget": .29, "diagnostics": d}
        self.assertEqual(failure.exception.code, "numerical_minimum_l1_exceeds_budget")
        self.assertFalse(d["all_feasible_edits_excluded"])
        row = d["rows"][0]
        self.assertAlmostEqual(row["minimum_l1_lp"]["computed_lower_bound"], .3, delta=2e-12)
        self.assertLessEqual(row["minimum_l1_lp"]["dual_norm"], 1. + 1e-15)
        self.assertEqual(d["counts"]["qp_calls"], 0)

    def test_mask_preserves_locked_nonzero_weights_and_negative_zero(self):
        request, generation = observed_fixture((.025, 0., .015))
        mask = np.array([[True, True, False], [False, False, False], [True, True, False]])
        original = request["weights"].view(np.uint64).copy()
        result = editor.edit(**request, editable_mask=mask, row_sum_budget=.2)
        self.evidence["masked_edit"] = {"request": request, "mask": mask,
                                        "observation_generation_only": generation, "result": result}
        np.testing.assert_array_equal(result["candidate_weights"][~mask].view(np.uint64), original[~mask])
        self.assertTrue(np.signbit(result["candidate_weights"][0, 2]))
        self.assertGreater(np.sum(np.abs(request["weights"][~mask])), 0.)
        np.testing.assert_allclose(result["delta"], generation["target_generation_delta"], atol=2e-11, rtol=0.)
        self.assertLessEqual(result["maximum_keep_prediction_change"], 1e-9)
        budget_request, _ = budget_fixture()
        budget_request["weights"][0, 2] = .02
        budget_request["keep_inputs"][0] = inverse(budget_request["physics"], budget_request["keep_boundaries"][0]) - budget_request["weights"] @ budget_request["keep_boundaries"][0]
        planted = budget_request["weights"].copy()
        planted[0, 1] = 0.
        budget_request["new_input"] = inverse(budget_request["physics"], budget_request["target_boundary"]) - planted @ budget_request["target_boundary"]
        constrained_mask = np.zeros((3, 3), dtype=bool)
        constrained_mask[0, :2] = True
        limited = editor.edit(**budget_request, editable_mask=constrained_mask, row_sum_budget=.43)
        self.evidence["constrained_mask_with_locked_mass"] = {"request": budget_request,
                                                               "mask": constrained_mask, "result": limited}
        self.assertEqual(limited["rows"][0]["locked_l1"], .02)
        self.assertLessEqual(np.max(limited["candidate_row_sums"]), .43)
        self.assertEqual(limited["candidate_weights"][0, 2].view(np.uint64), np.float64(.02).view(np.uint64))
        self.assertEqual(limited["rows"][0]["status"], "budget_constrained_projection")

    def test_dependent_constraints_and_zero_row_edit(self):
        request, generation = observed_fixture()
        request["keep_inputs"] = np.vstack((request["keep_inputs"], request["keep_inputs"][0]))
        request["keep_boundaries"] = np.vstack((request["keep_boundaries"], request["keep_boundaries"][0]))
        result = editor.edit(**request, row_sum_budget=.2)
        self.evidence["dependent_retention_rows"] = {"request": request, "result": result}
        np.testing.assert_allclose(result["delta"], generation["target_generation_delta"], atol=2e-11, rtol=0.)
        self.assertTrue(all(row["numerical_rank"] == 3 for row in result["rows"]))
        no_op = copy.deepcopy(request)
        no_op["target_boundary"] = layer.solve(no_op["physics"], no_op["new_input"], no_op["weights"],
                                                no_op["bias"], tolerance=1e-13)["boundary"]
        outputs = []
        for mask in (None, np.zeros((3, 3), dtype=bool)):
            output = editor.edit(**no_op, editable_mask=mask, row_sum_budget=.2)
            outputs.append(output)
            self.assertTrue(output["no_op"])
            self.assertEqual(output["counts"]["svd_calls"], 0)
            self.assertEqual(output["counts"]["optimizer_iterations"], 0)
            np.testing.assert_array_equal(output["candidate_weights"].view(np.uint64), no_op["weights"].view(np.uint64))
        self.evidence["verified_noops"] = {"request": no_op, "results": outputs}

    def test_locked_budget_and_near_dependent_constraints_are_not_optimized_away(self):
        request, _ = budget_fixture()
        mask = np.ones((3, 3), dtype=bool)
        mask[0] = [False, True, False]
        with self.assertRaises(editor.EditRejected) as locked:
            editor.edit(**request, editable_mask=mask, row_sum_budget=.29)
        self.assertEqual(locked.exception.code, "locked_entries_exceed_budget")
        near, _ = observed_fixture()
        near["target_boundary"] = np.array([.6 + 1e-13, .6, .2])
        near["new_input"] = inverse(near["physics"], near["target_boundary"]) - near["bias"] - near["weights"] @ near["target_boundary"] - np.array([.01, 0., 0.])
        with self.assertRaises(editor.EditRejected) as conflict:
            editor.edit(**near, row_sum_budget=.2)
        self.assertEqual(conflict.exception.code, "numerical_equality_conflict")
        self.evidence["locked_and_near_dependent_rejections"] = {
            "locked": locked.exception.diagnostics, "near_dependent": conflict.exception.diagnostics}

    def test_invalid_and_noisy_inputs_are_explicitly_rejected(self):
        request, _ = observed_fixture()
        failures = []
        for label, patch in (("nonfinite", {"target_boundary": [np.nan, 1., 1.]}),
                              ("integer_mask", {"editable_mask": np.ones((3, 3), dtype=int)}),
                              ("invalid_budget", {"row_sum_budget": 1.}),
                              ("invalid_iterations", {"qp_max_iterations": 0}),
                              ("invalid_guard", {"budget_guard": -1.})):
            with self.assertRaises(editor.EditRejected) as failure:
                editor.edit(**{**request, **patch})
            failures.append({"case": label, "diagnostics": failure.exception.diagnostics})
        noisy = copy.deepcopy(request)
        noisy["keep_inputs"][0, 0] += 1e-6
        with self.assertRaises(editor.EditRejected) as inconsistent:
            editor.edit(**noisy)
        self.assertEqual(inconsistent.exception.code, "inconsistent_keep_observations")
        failures.append({"case": "inconsistent_noisy_observation", "diagnostics": inconsistent.exception.diagnostics})
        self.evidence["invalid_requests"] = failures


if __name__ == "__main__":
    unittest.main(verbosity=2)
