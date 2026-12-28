"""Independent dense references and counterexamples for local profiling."""

import copy
import json
import unittest
from unittest.mock import patch

import numpy as np

import profile_algebra_checks as profiled


METRICS = {}
RANK_RTOL = 1e-12


def cosine_basis(size):
    position = np.arange(size, dtype=float)[:, None] + .5
    frequency = np.arange(size, dtype=float)[None, :]
    basis = np.cos(np.pi * position * frequency / size) * np.sqrt(2 / size)
    basis[:, 0] /= np.sqrt(2)
    return basis


def deterministic_blocks(shared_rank=5):
    blocks = []
    right = cosine_basis(20)
    for index, rows in enumerate((24, 27, 30)):
        left = cosine_basis(rows)
        singular = .25 + np.arange(18, dtype=float) / 12
        nuisance = (left[:, :18] * singular) @ right[:, :18].T
        mixer = .1 * np.sin((np.arange(18)[:, None] + 1) * (np.arange(5)[None, :] + 1) * .17)
        shared = left[:, :18] @ mixer + left[:, 18:23] @ np.diag(1 + .07 * index + .05 * np.arange(5))
        if shared_rank == 4:
            shared[:, 4] = 2 * shared[:, 0]
        residual = (left[:, :18] @ np.sin(np.arange(18) * .3 + .2 * index)
                    + left[:, 18:23] @ np.cos(np.arange(5) * .4 + .3 * index)
                    + (.2 + .1 * index) * left[:, 23])
        blocks.append({"residual": residual, "shared": shared, "nuisance": nuisance})
    return blocks


def dense_problem(blocks):
    shared_width = blocks[0]["shared"].shape[1]
    rows = sum(len(block["residual"]) for block in blocks)
    columns = shared_width + sum(block["nuisance"].shape[1] for block in blocks)
    matrix = np.zeros((rows, columns))
    row_offset, column_offset = 0, shared_width
    for block in blocks:
        row_stop = row_offset + len(block["residual"])
        column_stop = column_offset + block["nuisance"].shape[1]
        matrix[row_offset:row_stop, :shared_width] = block["shared"]
        matrix[row_offset:row_stop, column_offset:column_stop] = block["nuisance"]
        row_offset, column_offset = row_stop, column_stop
    return matrix, np.concatenate([block["residual"] for block in blocks])


def combined_step(result):
    return np.concatenate([result["shared_step"], *result["nuisance_steps"]])


def penalty_factor(width, scale):
    factor = np.diag(scale * (1 + .03 * np.arange(width)))
    if width > 1:
        factor[np.arange(width - 1), np.arange(1, width)] = .07 * scale
    return factor


def dense_penalty(factors):
    width = sum(factor.shape[1] for factor in factors)
    matrix = np.zeros((width, width))
    offset = 0
    for factor in factors:
        stop = offset + factor.shape[1]
        matrix[offset:stop, offset:stop] = factor
        offset = stop
    return matrix


class ProfileAlgebraTests(unittest.TestCase):
    def evaluate(self, blocks, **keywords):
        with patch.object(np.random, "default_rng", side_effect=AssertionError("Experimental RNG is forbidden")):
            return profiled.profile(blocks, rank_rtol=RANK_RTOL, **keywords)

    def close_scaled(self, actual, expected, matrix):
        actual, expected, matrix = np.asarray(actual), np.asarray(expected), np.asarray(matrix)
        bound = (256 * np.finfo(float).eps * max(matrix.shape, default=1)
                 * max(1., np.linalg.norm(matrix))
                 * max(1., np.linalg.norm(actual), np.linalg.norm(expected)))
        error = float(np.linalg.norm(actual - expected))
        self.assertLessEqual(error, bound)
        return error

    def test_rank_eighteen_blocks_match_full_joint_residual_minimum(self):
        blocks = deterministic_blocks()
        matrix, residual = dense_problem(blocks)
        result = self.evaluate(blocks)
        direction = combined_step(result)
        reference = np.linalg.lstsq(matrix, -residual, rcond=RANK_RTOL)[0]
        accepted_residual = residual + matrix @ direction
        reference_residual = residual + matrix @ reference
        error = self.close_scaled(accepted_residual, reference_residual, matrix)
        self.close_scaled(matrix.T @ accepted_residual, np.zeros(matrix.shape[1]), matrix)
        self.assertEqual(list(result["nuisance_ranks"]), [18, 18, 18])
        self.assertEqual(result["projected_shared_rank"], 5)
        self.assertEqual(np.linalg.matrix_rank(matrix, tol=RANK_RTOL * np.linalg.norm(matrix, 2)), 59)
        null_direction = np.zeros(65)
        null_basis = cosine_basis(20)[:, 18]
        for index, scale in enumerate((.3, -.4, .7)):
            null_direction[5 + 20 * index:25 + 20 * index] = scale * null_basis
        self.close_scaled(matrix @ (direction + null_direction), matrix @ direction, matrix)
        self.assertGreater(np.linalg.norm(null_direction), .1)
        self.assertGreater(.5 * float(reference_residual @ reference_residual), .01)
        METRICS["rank18"] = {"joint_shape": list(matrix.shape), "joint_rank": 59,
            "nuisance_ranks": [18, 18, 18], "shared_rank": 5,
            "fitted_residual_error": error, "minimum_loss": .5 * float(reference_residual @ reference_residual)}

    def test_shared_rank_deficiency_and_minimum_norm_semantics(self):
        blocks = deterministic_blocks(shared_rank=4)
        matrix, residual = dense_problem(blocks)
        result = self.evaluate(blocks)
        reference = np.linalg.lstsq(matrix, -residual, rcond=RANK_RTOL)[0]
        error = self.close_scaled(matrix @ combined_step(result), matrix @ reference, matrix)
        self.assertEqual(result["projected_shared_rank"], 4)
        scalar = [{"residual": np.array([1.]), "shared": np.ones((1, 1)), "nuisance": np.ones((1, 1))}]
        scalar_result = self.evaluate(scalar)
        sequential = combined_step(scalar_result)
        joint = np.linalg.lstsq(np.ones((1, 2)), -np.ones(1), rcond=RANK_RTOL)[0]
        self.close_scaled(sequential, np.array([0., -1.]), np.ones((1, 2)))
        self.close_scaled(joint, np.array([-.5, -.5]), np.ones((1, 2)))
        self.assertAlmostEqual(float(1 + sequential.sum()), 0., places=13)
        self.assertGreater(np.linalg.norm(sequential - joint), .5)
        METRICS["shared_rank_deficient"] = {"shared_rank": 4, "fitted_residual_error": error,
            "sequential_scalar_step": sequential.tolist(), "joint_minimum_norm_scalar_step": joint.tolist()}

    def test_nonidentity_damping_matches_independent_augmented_least_squares(self):
        blocks = deterministic_blocks()
        factors = [penalty_factor(5, .3), *[penalty_factor(20, .2 + .03 * index) for index in range(3)]]
        penalties = [factor.T @ factor for factor in factors]
        result = self.evaluate(blocks, shared_penalty=penalties[0], nuisance_penalties=penalties[1:])
        direction = combined_step(result)
        matrix, residual = dense_problem(blocks)
        penalty = dense_penalty(factors)
        augmented = np.vstack((matrix, penalty))
        augmented_target = np.r_[-residual, np.zeros(penalty.shape[0])]
        reference = np.linalg.lstsq(augmented, augmented_target, rcond=RANK_RTOL)[0]
        error = self.close_scaled(direction, reference, augmented)
        accepted_residual = residual + matrix @ direction
        normal = matrix.T @ accepted_residual + penalty.T @ (penalty @ direction)
        self.close_scaled(normal, np.zeros(len(direction)), augmented)
        residual_loss = .5 * float(accepted_residual @ accepted_residual)
        model_value = residual_loss + .5 * float(np.linalg.norm(penalty @ direction) ** 2)
        self.close_scaled(result["predicted_residual_loss"], residual_loss, augmented)
        self.close_scaled(result["penalized_model_value"], model_value, augmented)
        self.close_scaled(result["gradient_dot_step"], float((matrix.T @ residual) @ direction), augmented)
        self.assertGreater(model_value - residual_loss, 1e-3)
        METRICS["nonidentity_damping"] = {"joint_step_error": error,
            "normal_residual_norm": float(np.linalg.norm(normal)), "residual_loss": residual_loss,
            "penalized_model_value": model_value, "full_step_unique": True}

    def test_damped_profile_is_not_a_residual_projection(self):
        nuisance = np.array([[1., 2.], [2., -.5], [.3, 1.]])
        shared = np.array([[.2], [1.1], [-.7]])
        residual = np.array([1.2, -.4, .8])
        damping = .4
        result = self.evaluate([{"residual": residual, "shared": shared, "nuisance": nuisance}],
            shared_penalty=np.array([[.2]]), nuisance_penalties=[damping * np.eye(2)])
        conditional = residual + shared @ result["shared_step"]
        conditional_step = result["nuisance_steps"][0]
        schur = np.eye(3) - nuisance @ np.linalg.solve(nuisance.T @ nuisance + damping * np.eye(2), nuisance.T)
        fitted = conditional + nuisance @ conditional_step
        self.close_scaled(fitted, schur @ conditional, nuisance)
        residual_loss = .5 * float(fitted @ fitted)
        profiled_value = .5 * float(conditional @ schur @ conditional)
        penalty = .5 * damping * float(conditional_step @ conditional_step)
        self.close_scaled(residual_loss, .5 * float(conditional @ schur @ schur @ conditional), nuisance)
        self.close_scaled(profiled_value - residual_loss, penalty, nuisance)
        self.assertGreater(penalty, 1e-3)
        self.assertGreater(np.linalg.norm(schur @ schur - schur), 1e-3)
        METRICS["damped_values"] = {"residual_loss": residual_loss, "profiled_penalized_value": profiled_value,
            "nuisance_penalty": penalty, "projection_defect": float(np.linalg.norm(schur @ schur - schur))}

    def test_clipping_can_increase_loss_and_bounded_kkt_reference_is_better(self):
        matrix = np.array([[1., 2.], [0., .5]])
        residual = np.array([0., -.5])
        blocks = [{"residual": residual, "shared": matrix[:, :1], "nuisance": matrix[:, 1:]}]
        direction = combined_step(self.evaluate(blocks))
        self.close_scaled(direction, np.array([-2., 1.]), matrix)
        clipped = np.clip(direction, -1., 1.)
        constrained = np.array([-1., 9 / 17])
        loss = lambda point: .5 * float(np.linalg.norm(residual + matrix @ point) ** 2)
        self.assertAlmostEqual(loss(np.zeros(2)), 1 / 8, places=14)
        self.assertAlmostEqual(loss(clipped), 1 / 2, places=13)
        self.assertAlmostEqual(loss(constrained), 1 / 34, places=14)
        self.close_scaled(matrix.T @ (residual + matrix @ constrained), np.array([1 / 17, 0.]), matrix)
        self.assertGreater(loss(clipped), loss(np.zeros(2)))
        gradient = matrix.T @ residual
        accepted = None
        for alpha in (1., .5, .25, .125):
            if loss(alpha * clipped) <= loss(np.zeros(2)) + .1 * alpha * float(gradient @ clipped):
                accepted = alpha
                break
        self.assertEqual(accepted, .25)
        self.assertEqual((-1 - (-1)) / (-.2), 0.)
        METRICS["bounds_counterexample"] = {"initial_loss": 1 / 8, "clipped_loss": loss(clipped),
            "constrained_loss": loss(constrained), "constrained_point": constrained.tolist(),
            "accepted_joint_backtracking_alpha": accepted, "bounded_optimizer_calls": 0}

    def test_joint_scaling_predictions_and_reprofiling_are_distinct(self):
        blocks = deterministic_blocks()
        factors = [penalty_factor(5, .4), *[penalty_factor(20, .25) for _ in range(3)]]
        penalties = [factor.T @ factor for factor in factors]
        result = self.evaluate(blocks, shared_penalty=penalties[0], nuisance_penalties=penalties[1:])
        direction = combined_step(result)
        matrix, residual = dense_problem(blocks)
        penalty = dense_penalty(factors)
        slope = float((matrix.T @ residual) @ direction)
        self.assertLess(slope, 0)
        initial_loss = .5 * float(residual @ residual)
        maximum_error = 0.
        for alpha in (.25, .5, 1.):
            residual_drop = -alpha * slope - .5 * alpha ** 2 * float(np.linalg.norm(matrix @ direction) ** 2)
            model_drop = residual_drop - .5 * alpha ** 2 * float(np.linalg.norm(penalty @ direction) ** 2)
            actual_linear_loss = .5 * float(np.linalg.norm(residual + alpha * matrix @ direction) ** 2)
            actual_model = actual_linear_loss + .5 * alpha ** 2 * float(np.linalg.norm(penalty @ direction) ** 2)
            maximum_error = max(maximum_error, self.close_scaled(residual_drop, initial_loss - actual_linear_loss, matrix),
                                self.close_scaled(model_drop, initial_loss - actual_model, matrix))
        block = blocks[0]
        nuisance = block["nuisance"]
        reprofiled = -np.linalg.solve(nuisance.T @ nuisance + penalties[1],
            nuisance.T @ (block["residual"] + block["shared"] @ (.25 * result["shared_step"])))
        difference = float(np.linalg.norm(reprofiled - .25 * result["nuisance_steps"][0]))
        self.assertGreater(difference, .1)
        METRICS["joint_scaling"] = {"prediction_identity_error": maximum_error, "original_slope": slope,
            "reprofile_vs_scaled_nuisance_difference": difference}

    def test_zero_width_shared_nuisance_and_all_parameters(self):
        residual = np.array([1., 2.])
        column = residual[:, None]
        empty = np.empty((2, 0))
        nuisance_only = self.evaluate([{"residual": residual, "shared": empty, "nuisance": column}])
        shared_only = self.evaluate([{"residual": residual, "shared": column, "nuisance": empty}])
        no_parameters = self.evaluate([{"residual": residual, "shared": empty, "nuisance": empty}])
        self.assertEqual(nuisance_only["shared_step"].shape, (0,))
        self.assertEqual(nuisance_only["projected_shared_rank"], 0)
        self.assertEqual(nuisance_only["reduced_model_rank"], 0)
        self.close_scaled(nuisance_only["nuisance_steps"][0], [-1.], column)
        self.close_scaled(shared_only["shared_step"], [-1.], column)
        self.assertEqual(shared_only["nuisance_steps"][0].shape, (0,))
        self.assertEqual(no_parameters["predicted_residual_loss"], 2.5)
        self.assertEqual(no_parameters["gradient_dot_step"], 0.)
        METRICS["zero_widths"] = {"shared_only": True, "nuisance_only": True,
                                  "no_parameters_loss": no_parameters["predicted_residual_loss"]}

    def test_penalty_rank_is_not_data_identifiability_and_curvature_is_preserved(self):
        blocks = [{"residual": np.array([1.]), "shared": np.ones((1, 1)), "nuisance": np.ones((1, 1))}]
        answer = self.evaluate(blocks, shared_penalty=np.array([[.1]]), nuisance_penalties=[np.array([[.1]])])
        self.assertEqual(answer["projected_shared_rank"], 0)
        self.assertEqual(answer["reduced_model_rank"], 1)
        self.close_scaled(combined_step(answer), np.array([-1., -1.]) / 2.1, np.ones((1, 2)))
        weak = [{"residual": np.ones(2), "shared": np.eye(2), "nuisance": np.empty((2, 0))}]
        with self.assertRaisesRegex(ValueError, "penalty curvature"):
            profiled.profile(weak, shared_penalty=np.diag([1., 1e-24]), rank_rtol=.8)
        accepted = self.evaluate(weak, shared_penalty=np.diag([1., 1e-24]))
        self.close_scaled(accepted["shared_step"], [-.5, -1.], np.eye(2))
        METRICS["penalty_rank"] = {"geometric_rank": 0, "penalized_rank": 1,
                                   "material_penalty_curvature_discard_rejected": True}

    def test_projection_roundoff_does_not_create_identifiability(self):
        nuisance = cosine_basis(9)[:, :4]
        shared = nuisance @ np.array([[1., .2], [.3, .4], [.7, .1], [.2, .6]])
        blocks = [{"residual": np.arange(9, dtype=float) / 9, "shared": shared, "nuisance": nuisance}]
        answer = profiled.profile(blocks, rank_rtol=0.)
        self.assertEqual(answer["projected_shared_rank"], 0)
        self.assertEqual(answer["reduced_model_rank"], 0)
        floor = answer["rank_diagnostics"]["geometric_shared"]["projection_roundoff_floor"]
        self.assertGreater(floor, 0.)
        METRICS["projection_floor"] = {"rank_rtol": 0., "input_scale_floor": floor,
                                       "geometric_rank": 0, "model_rank": 0}

    def test_invalid_inputs_are_rejected_without_mutating_valid_blocks(self):
        blocks = deterministic_blocks()
        snapshot = copy.deepcopy(blocks)
        self.evaluate(blocks)
        for actual, expected in zip(blocks, snapshot):
            for key in actual:
                np.testing.assert_array_equal(actual[key], expected[key])
        bad_blocks = copy.deepcopy(blocks)
        bad_blocks[0]["residual"][0] = np.nan
        with self.assertRaises((ValueError, TypeError)):
            self.evaluate(bad_blocks)
        with self.assertRaises((ValueError, TypeError)):
            self.evaluate(blocks, shared_penalty=-np.eye(5))
        nonsymmetric = np.eye(5)
        nonsymmetric[0, 1] = .5
        with self.assertRaises((ValueError, TypeError)):
            self.evaluate(blocks, shared_penalty=nonsymmetric)
        with self.assertRaises((ValueError, TypeError)):
            self.evaluate(blocks, nuisance_penalties=[np.eye(20)])
        with self.assertRaises((ValueError, TypeError)):
            profiled.profile(blocks, rank_rtol=-1.)
        METRICS["invalid_controls"] = {"nonfinite_residual": True, "negative_penalty": True,
            "nonsymmetric_penalty": True, "missing_penalty_block": True, "negative_rank_threshold": True,
            "input_mutation": False}


if __name__ == "__main__":
    outcome = unittest.main(exit=False, verbosity=2)
    print("PROFILE_ALGEBRA_METRICS " + json.dumps(METRICS, sort_keys=True), flush=True)
    raise SystemExit(0 if outcome.result.wasSuccessful() else 1)
