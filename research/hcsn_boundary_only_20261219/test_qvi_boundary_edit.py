"""Tiny observed-boundary edit checks; no training or qualification seeds.

HCSN_QVI_EDIT_EVIDENCE optionally names a new JSON evidence file. Tests retain
the original observations, all accepted/rejected candidates and predictions.
"""

import copy
import json
import os
from pathlib import Path
import time
import unittest

import numpy as np

import qvi_boundary_edit as editor
import qvi_boundary_layer as layer


def fixed_physics():
    p = {"drift": .1, "diffusion": .5, "discount": .8, "refractory": .4,
         "reset_level": 1., "reward_slope": 1.2, "event_cost": .15}
    return [p.copy() for _ in range(3)]


def inverse(physics, boundary):
    return np.array([layer.inverse_boundary(p, value)["center"] for p, value in zip(physics, boundary)])


def observed_fixture(coefficients=(.025, -.02, .015)):
    physics = fixed_physics()
    weights = np.array([[.01, .02, -0.], [-.015, 0., .01], [.005, -.01, .015]])
    bias = np.array([.03, -.02, .01])
    kept = np.array([[.4, .4, .2], [.8, .8, -.1]])
    probes = np.array([inverse(physics, row) - bias - weights @ row for row in kept])
    planted_delta = np.outer(np.array(coefficients), [1., -1., 0.])
    planted = weights + planted_delta
    new_input = np.array([.5, 2.4, 1.])
    target = layer.solve(physics, new_input, planted, bias, tolerance=1e-13)["boundary"]
    return {"physics": physics, "weights": weights, "bias": bias,
            "keep_inputs": probes, "keep_boundaries": kept, "new_input": new_input,
            "target_boundary": target}, {"target_generation_weights": planted,
                                          "target_generation_delta": planted_delta}


def serializable(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, dict):
        return {k: serializable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serializable(v) for v in value]
    return value


class QviBoundaryEditTests(unittest.TestCase):
    evidence = {}

    @classmethod
    def tearDownClass(cls):
        destination = os.environ.get("HCSN_QVI_EDIT_EVIDENCE")
        if destination:
            with Path(destination).open("x") as stream:
                json.dump(serializable({"schema": "hcsn.qvi-boundary-edit.development.v1",
                                        "cases": cls.evidence}), stream, indent=2, allow_nan=False)
                stream.write("\n")

    def test_nonzero_three_cell_edit_preserves_two_observed_inputs(self):
        request, generation = observed_fixture()
        unchanged = copy.deepcopy(request)
        before = time.perf_counter()
        result = editor.edit(**request, row_sum_budget=.2)
        outer_elapsed = time.perf_counter() - before
        self.evidence["nonzero_edit"] = {"request": request, "observation_generation_only": generation,
                                         "result": result, "outer_elapsed_seconds": outer_elapsed}
        self.assertTrue(result["accepted"])
        self.assertFalse(result["no_op"])
        np.testing.assert_allclose(result["delta"], generation["target_generation_delta"], atol=2e-11, rtol=0.)
        np.testing.assert_allclose(result["after_keep_predictions"], request["keep_boundaries"], atol=1e-9, rtol=0.)
        np.testing.assert_allclose(result["after_new_prediction"], request["target_boundary"], atol=1e-9, rtol=0.)
        self.assertLessEqual(result["maximum_keep_prediction_change"], result["limits"]["prediction_tolerance"])
        self.assertGreater(float(np.max(np.abs(result["before_new_prediction"] - request["target_boundary"]))), 1e-4)
        self.assertEqual(result["counts"]["svd_calls"], 1)
        self.assertEqual(result["counts"]["forward_solve_calls"], 6)
        self.assertEqual(result["counts"]["inverse_boundary_calls"], 9)
        self.assertEqual(result["optimizer_steps"], 0)
        self.assertLessEqual(result["wall_seconds"], outer_elapsed)
        for key in request:
            if key != "physics":
                np.testing.assert_array_equal(request[key], unchanged[key])
        self.assertEqual(request["physics"], unchanged["physics"])
        # The observation generator's planted weights are not editor inputs.
        self.assertNotIn("target_generation_weights", request)
        self.assertFalse(np.shares_memory(result["candidate_weights"], request["weights"]))
        np.testing.assert_array_equal(request["weights"], unchanged["weights"])

    def test_boolean_mask_and_bitwise_protected_positions(self):
        request, generation = observed_fixture((.025, 0., .015))
        mask = np.array([[True, True, False], [False, False, False], [True, True, False]])
        before_bits = request["weights"][~mask].view(np.uint64).copy()
        result = editor.edit(**request, editable_mask=mask, row_sum_budget=.2)
        self.evidence["masked_edit"] = {"request": request, "mask": mask,
                                        "observation_generation_only": generation, "result": result}
        np.testing.assert_array_equal(result["candidate_weights"][~mask].view(np.uint64), before_bits)
        self.assertTrue(np.signbit(result["candidate_weights"][0, 2]))
        self.assertTrue(result["protected_entries_bitwise_unchanged"])
        np.testing.assert_array_equal(result["delta"][~mask], np.zeros(np.count_nonzero(~mask)))
        np.testing.assert_allclose(result["after_new_prediction"], request["target_boundary"], atol=1e-9, rtol=0.)

    def test_full_span_and_near_null_conflicts_are_rejected(self):
        request, _ = observed_fixture()
        full = copy.deepcopy(request)
        full["keep_boundaries"] = np.vstack((request["keep_boundaries"], [.3, -.2, .4]))
        full["keep_inputs"] = np.array([inverse(full["physics"], row) - full["bias"] - full["weights"] @ row
                                        for row in full["keep_boundaries"]])
        with self.assertRaises(editor.EditRejected) as full_error:
            editor.edit(**full, row_sum_budget=.2)
        self.assertEqual(full_error.exception.code, "projection_too_small")
        near = copy.deepcopy(request)
        near["target_boundary"] = np.array([.6 + 1e-12, .6, .2])
        near["new_input"] = (inverse(near["physics"], near["target_boundary"]) - near["bias"]
                             - near["weights"] @ near["target_boundary"] - np.array([.001, 0., 0.]))
        with self.assertRaises(editor.EditRejected) as near_error:
            editor.edit(**near, row_sum_budget=.2)
        self.assertEqual(near_error.exception.code, "projection_too_small")
        self.evidence["nullspace_rejections"] = {
            "full_span_request": full, "full_span_diagnostics": full_error.exception.diagnostics,
            "near_null_request": near, "near_null_diagnostics": near_error.exception.diagnostics,
        }

    def test_budget_rejects_only_minimum_l2_candidate_not_every_feasible_edit(self):
        physics = fixed_physics()
        weights = np.array([[.3, -.1, 0.], [0., 0., 0.], [0., 0., 0.]])
        bias = np.zeros(3)
        kept = np.array([[0., 0., 1.]])
        probes = np.array([inverse(physics, kept[0]) - bias - weights @ kept[0]])
        target = np.array([2., 1., .5])
        alternative = weights.copy()
        alternative[0, 1] = 0.
        new_u = inverse(physics, target) - bias - alternative @ target
        request = {"physics": physics, "weights": weights, "bias": bias, "keep_inputs": probes,
                   "keep_boundaries": kept, "new_input": new_u, "target_boundary": target}
        with self.assertRaises(editor.EditRejected) as error:
            editor.edit(**request, row_sum_budget=.41)
        diagnostics = error.exception.diagnostics
        self.assertEqual(error.exception.code, "candidate_exceeds_budget")
        self.assertFalse(diagnostics["all_feasible_edits_excluded"])
        np.testing.assert_allclose(diagnostics["delta"][0], [.04, .02, 0.], atol=2e-12, rtol=0.)
        self.assertAlmostEqual(diagnostics["candidate_row_sums"][0], .42, delta=2e-12)
        self.assertLessEqual(np.max(np.sum(np.abs(alternative), axis=1)), .41)
        alternative_kept = layer.solve(physics, probes[0], alternative, bias, tolerance=1e-12)["boundary"]
        alternative_new = layer.solve(physics, new_u, alternative, bias, tolerance=1e-12)["boundary"]
        np.testing.assert_allclose(alternative_kept, kept[0], atol=1e-9, rtol=0.)
        np.testing.assert_allclose(alternative_new, target, atol=1e-9, rtol=0.)
        self.evidence["budget_rejection_with_feasible_alternative"] = {
            "request": request, "budget": .41, "rejected_candidate": diagnostics,
            "alternative_weights": alternative, "alternative_delta": alternative - weights,
            "alternative_keep_prediction": alternative_kept, "alternative_new_prediction": alternative_new,
        }

    def test_already_satisfied_target_is_verified_noop(self):
        request, _ = observed_fixture()
        request["target_boundary"] = layer.solve(request["physics"], request["new_input"], request["weights"],
                                                  request["bias"], tolerance=1e-13)["boundary"]
        original_bits = request["weights"].view(np.uint64).copy()
        result = editor.edit(**request, editable_mask=np.zeros((3, 3), dtype=bool), row_sum_budget=.2)
        default_mask_result = editor.edit(**request, row_sum_budget=.2)
        self.evidence["verified_noop"] = {"request": request, "result": result,
                                          "default_mask_result": default_mask_result}
        self.assertTrue(result["no_op"])
        self.assertEqual(result["counts"]["svd_calls"], 0)
        self.assertEqual(result["counts"]["forward_solve_calls"], 6)
        np.testing.assert_array_equal(result["candidate_weights"].view(np.uint64), original_bits)
        np.testing.assert_array_equal(result["delta"], np.zeros((3, 3)))
        self.assertTrue(default_mask_result["no_op"])
        np.testing.assert_array_equal(default_mask_result["candidate_weights"].view(np.uint64), original_bits)

    def test_illegal_inputs_and_inconsistent_preservation_are_rejected(self):
        request, _ = observed_fixture()
        cases = []
        bad = copy.deepcopy(request)
        bad["keep_boundaries"][0, 0] += .01
        with self.assertRaises(editor.EditRejected) as mismatch:
            editor.edit(**bad)
        self.assertEqual(mismatch.exception.code, "inconsistent_keep_observations")
        cases.append({"name": "inconsistent_preservation", "diagnostics": mismatch.exception.diagnostics})
        for label, changes in (("integer_mask", {"editable_mask": np.ones((3, 3), dtype=int)}),
                               ("wrong_mask_shape", {"editable_mask": np.ones((2, 3), dtype=bool)}),
                               ("noncontractive_budget", {"row_sum_budget": 1.}),
                               ("negative_rank_tolerance", {"rank_relative_tolerance": -1.}),
                               ("nonfinite_target", {"target_boundary": [np.nan, 1., 1.]}),
                               ("wrong_input_shape", {"new_input": [1., 1.]})):
            current = {**request, **changes}
            with self.assertRaises(editor.EditRejected) as error:
                editor.edit(**current)
            cases.append({"name": label, "code": error.exception.code,
                          "diagnostics": error.exception.diagnostics})
        invalid_physics = copy.deepcopy(request)
        invalid_physics["physics"][0]["diffusion"] = 0.
        with self.assertRaises(editor.EditRejected) as physical_error:
            editor.edit(**invalid_physics)
        cases.append({"name": "invalid_physics", "code": physical_error.exception.code,
                      "diagnostics": physical_error.exception.diagnostics})
        original = request["weights"].copy()
        with self.assertRaises(editor.EditRejected) as forbidden:
            editor.edit(**request, editable_mask=np.zeros((3, 3), dtype=bool))
        self.assertEqual(forbidden.exception.code, "no_editable_coordinates")
        np.testing.assert_array_equal(request["weights"], original)
        cases.append({"name": "nonzero_target_no_editable_coordinates", "diagnostics": forbidden.exception.diagnostics})
        self.evidence["invalid_requests"] = cases


if __name__ == "__main__":
    unittest.main(verbosity=2)
