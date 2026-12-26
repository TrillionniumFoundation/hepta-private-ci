"""Independent full-softmax dual checks for the matrix curvature gap."""

import unittest

import numpy as np

from curvature_gap import CurvatureGap, constrained_matrix_gap


def dense_fenchel_oracle(hidden, base_logits, labels, editable_columns, delta,
                         quadratic_matrix, constraint_matrix, bounds,
                         multipliers):
    """Evaluate the entropy dual at its quadratic minimizer, not via a gap."""
    sample_count, vocabulary_size = base_logits.shape
    feature_count, column_count = delta.shape
    parameter_count = feature_count * column_count
    operator = np.zeros((sample_count, vocabulary_size, parameter_count))
    for column, vocabulary_column in enumerate(editable_columns):
        for feature in range(feature_count):
            operator[:, vocabulary_column, feature + feature_count * column] = (
                hidden[:, feature]
            )
    vector = delta.reshape(-1, order="F")
    logits = base_logits + np.einsum("nvp,p->nv", operator, vector)
    shifted = logits - logits.max(axis=1, keepdims=True)
    log_probabilities = shifted - np.log(
        np.exp(shifted).sum(axis=1, keepdims=True)
    )
    probabilities = np.exp(log_probabilities)
    targets = np.eye(vocabulary_size)[labels]
    tangent = np.einsum(
        "nvp,nv->p", operator, probabilities - targets
    ) / sample_count
    hessian = np.kron(np.eye(column_count), quadratic_matrix)
    primal = float(
        -log_probabilities[np.arange(sample_count), labels].mean()
        + 0.5 * vector @ hessian @ vector
    )
    entropy_intercept = float(np.mean(
        np.sum((probabilities - targets) * base_logits, axis=1)
        - np.sum(probabilities * log_probabilities, axis=1)
    ))
    adjoint_vector = constraint_matrix.T @ multipliers
    dual_linear = tangent + adjoint_vector
    dual_minimizer = np.linalg.solve(hessian, -dual_linear)
    dual = float(
        entropy_intercept - multipliers @ bounds
        + dual_linear @ dual_minimizer
        + 0.5 * dual_minimizer @ hessian @ dual_minimizer
    )
    gradient_vector = tangent + hessian @ vector
    slacks = bounds - constraint_matrix @ vector
    return {
        "primal": primal, "dual": dual, "gap": primal - dual,
        "gradient": gradient_vector.reshape(delta.shape, order="F"),
        "adjoint": adjoint_vector.reshape(delta.shape, order="F"),
        "slacks": slacks,
        "complementarity": float(multipliers @ slacks),
        "residual_norm": float(np.linalg.norm(gradient_vector + adjoint_vector)),
    }


class CurvatureGapTests(unittest.TestCase):
    def setUp(self):
        self.hidden = np.array([[1.0, 0.2], [-0.4, 1.3], [0.7, -0.8]])
        self.base_logits = np.array([
            [0.2, -0.5, 0.3, 1.0, -0.2],
            [0.1, 0.6, -0.4, 0.2, 0.7],
            [-0.3, 0.5, 0.8, -0.1, 0.4],
        ])
        self.labels = np.array([0, 4, 2])
        self.editable_columns = [4, 1, 3]
        self.delta = np.array([[0.25, -0.3, 0.6], [-0.15, 0.4, 0.1]])
        self.quadratic = np.array([[2.0, 0.45], [0.45, 1.3]])
        self.constraints = np.array([
            [1.0, 0.5, -0.2, 0.0, 0.7, -0.3],
            [-0.4, 0.2, 1.1, -0.6, 0.3, 0.5],
            [0.1, -0.9, 0.4, 0.8, -0.5, 1.2],
        ])
        self.multipliers = np.array([0.6, 0.35, 0.2])
        self.bounds = (
            self.constraints @ self.delta.reshape(-1, order="F")
            + np.array([0.0, 0.3, 1.1])
        )

    def oracle(self, constraints=None, bounds=None, multipliers=None):
        return dense_fenchel_oracle(
            self.hidden, self.base_logits, self.labels, self.editable_columns,
            self.delta, self.quadratic,
            self.constraints if constraints is None else constraints,
            self.bounds if bounds is None else bounds,
            self.multipliers if multipliers is None else multipliers,
        )

    def assert_matches_dual(self, result, oracle, constraint_count):
        self.assertIsInstance(result, CurvatureGap)
        self.assertEqual(result.constraint_count, constraint_count)
        np.testing.assert_allclose(
            [result.gap_upper_diagnostic, result.stationarity_term,
             result.complementarity_term, result.stationarity_residual_norm,
             result.dual_lower_diagnostic],
            [oracle["gap"], oracle["gap"] - oracle["complementarity"],
             oracle["complementarity"], oracle["residual_norm"], oracle["dual"]],
            rtol=3e-12, atol=2e-12,
        )

    def test_dense_full_softmax_fenchel_identity(self):
        oracle = self.oracle()
        result = constrained_matrix_gap(
            oracle["gradient"], self.quadratic, self.multipliers,
            oracle["slacks"], oracle["adjoint"], oracle["primal"],
        )
        self.assert_matches_dual(result, oracle, 3)

    def test_boundary_kkt_with_nonzero_gradient_has_zero_gap(self):
        oracle = dense_fenchel_oracle(
            np.array([[1.0]]), np.zeros((1, 2)), np.array([1]), [1],
            np.zeros((1, 1)), np.array([[2.0]]), np.array([[1.0]]),
            np.array([0.0]), np.array([0.5]),
        )
        self.assertGreater(np.linalg.norm(oracle["gradient"]), 0.1)
        result = constrained_matrix_gap(
            oracle["gradient"], np.array([[2.0]]), np.array([0.5]),
            oracle["slacks"], oracle["adjoint"], oracle["primal"],
        )
        self.assert_matches_dual(result, oracle, 1)
        self.assertEqual(
            (result.gap_upper_diagnostic, result.stationarity_term,
             result.complementarity_term, result.stationarity_residual_norm),
            (0.0, 0.0, 0.0, 0.0),
        )

    def test_empty_constraint_forms_match_unconstrained_dual(self):
        empty = np.empty(0)
        oracle = self.oracle(np.empty((0, self.delta.size)), empty, empty)
        implicit = constrained_matrix_gap(
            oracle["gradient"], self.quadratic, primal_value=oracle["primal"]
        )
        explicit = constrained_matrix_gap(
            oracle["gradient"], self.quadratic, empty, empty,
            np.zeros_like(self.delta), oracle["primal"],
        )
        self.assert_matches_dual(implicit, oracle, 0)
        self.assert_matches_dual(explicit, oracle, 0)
        self.assertEqual(implicit, explicit)

    def test_dual_lower_is_optional(self):
        oracle = self.oracle()
        result = constrained_matrix_gap(oracle["gradient"], self.quadratic)
        self.assertIsNone(result.dual_lower_diagnostic)
        self.assertGreater(result.gap_upper_diagnostic, 0.0)

    def test_nonzero_slack_multiplier_remains_at_zero_residual(self):
        unconstrained = self.oracle(
            np.empty((0, self.delta.size)), np.empty(0), np.empty(0)
        )
        multipliers = np.array([2.0])
        constraints = -unconstrained["gradient"].reshape(1, -1, order="F") / 2.0
        bounds = constraints @ self.delta.reshape(-1, order="F") + 0.25
        oracle = self.oracle(constraints, bounds, multipliers)
        result = constrained_matrix_gap(
            oracle["gradient"], self.quadratic, multipliers,
            oracle["slacks"], oracle["adjoint"], oracle["primal"],
        )
        self.assert_matches_dual(result, oracle, 1)
        self.assertEqual(result.stationarity_term, 0.0)
        self.assertAlmostEqual(result.gap_upper_diagnostic, 0.5, places=14)

    def test_column_major_order_matches_dense_vocabulary_operator(self):
        oracle = self.oracle()
        result = constrained_matrix_gap(
            oracle["gradient"], self.quadratic, self.multipliers,
            oracle["slacks"], oracle["adjoint"], oracle["primal"],
        )
        self.assert_matches_dual(result, oracle, 3)
        residual_f = (oracle["gradient"] + oracle["adjoint"]).reshape(-1, order="F")
        wrong_order = np.kron(self.quadratic, np.eye(self.delta.shape[1]))
        wrong_gap = (
            0.5 * residual_f @ np.linalg.solve(wrong_order, residual_f)
            + oracle["complementarity"]
        )
        self.assertGreater(abs(wrong_gap - oracle["gap"]), 1e-3)

    def test_negative_slacks_are_rejected(self):
        for negative in [-0.25, -np.finfo(float).eps]:
            with self.subTest(slack=negative), self.assertRaises(ValueError):
                constrained_matrix_gap(
                    np.ones((2, 3)), self.quadratic, np.array([0.0]),
                    np.array([negative]), np.zeros((2, 3)),
                )

    def test_negative_multipliers_are_rejected(self):
        for negative in [-0.25, -np.finfo(float).eps]:
            with self.subTest(multiplier=negative), self.assertRaises(ValueError):
                constrained_matrix_gap(
                    np.ones((2, 3)), self.quadratic, np.array([negative]),
                    np.array([0.0]), np.zeros((2, 3)),
                )

    def test_complex_inputs_are_rejected(self):
        arguments = {
            "gradient": np.ones((2, 3)),
            "quadratic_matrix": self.quadratic,
            "multipliers": np.array([0.7]),
            "constraint_slacks": np.array([0.2]),
            "constraint_adjoint": np.zeros((2, 3)),
            "primal_value": 1.2,
        }
        for name, value in arguments.items():
            for imaginary in [0.0, 0.25]:
                candidate = dict(arguments)
                candidate[name] = np.asarray(value, dtype=complex) + imaginary * 1j
                with self.subTest(argument=name, imaginary=imaginary):
                    with self.assertRaises((TypeError, ValueError)):
                        constrained_matrix_gap(**candidate)

    def test_quadratic_matrix_must_be_exactly_symmetric(self):
        for lower in [0.7, np.nextafter(0.45, np.inf)]:
            matrix = np.array([[2.0, 0.45], [lower, 1.3]])
            with self.subTest(lower=lower), self.assertRaises(ValueError):
                constrained_matrix_gap(np.ones((2, 3)), matrix)
        matrix = np.array(
            [[2**54, 2**53], [2**53 + 1, 2**54]], dtype=np.int64
        )
        self.assertFalse(np.array_equal(matrix, matrix.T))
        self.assertTrue(np.array_equal(matrix.astype(float), matrix.astype(float).T))
        with self.subTest(integer_asymmetry=True), self.assertRaises(ValueError):
            constrained_matrix_gap(np.ones((2, 3)), matrix)

    def test_quadratic_matrix_must_be_positive_definite(self):
        matrices = [
            np.array([[1.0, 2.0], [2.0, 1.0]]),
            np.array([[1.0, 1.0], [1.0, 1.0]]),
            np.array([[-1.0, 0.0], [0.0, -2.0]]),
        ]
        for matrix in matrices:
            with self.subTest(matrix=matrix), self.assertRaises(ValueError):
                constrained_matrix_gap(np.ones((2, 3)), matrix)


if __name__ == "__main__":
    unittest.main()
