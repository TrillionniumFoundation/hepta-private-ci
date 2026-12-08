"""One cached-model direction; no fitting, label access, or adoption here."""
import time

import numpy as np

MU = 1e-4
CHECK_TOLERANCE = 2e-12
DIRECTION_COST_KEYS = (
    "direction_attempts", "direction_cholesky_calls", "direction_cholesky_seconds",
    "direction_triangle_calls", "direction_triangle_rows", "direction_triangle_seconds",
    "direction_dot_calls", "direction_matmul_calls", "direction_scalar_multiplies",
    "direction_kron_calls", "direction_kron_scalar_multiplies", "direction_norm_calls",
    "direction_norm_positions", "direction_validation_positions", "direction_elementwise_positions",
    "direction_scalar_divisions", "direction_scalar_subtractions", "direction_capture_bytes",
    "direction_capture_seconds", "direction_seconds", "direction_process_seconds")


class DirectionOperations:
    def __init__(self, cost, captured):
        self.cost, self.captured = cost, captured

    def keep(self, name, value):
        began = time.perf_counter()
        saved = np.asarray(value).copy()
        self.captured[name] = saved
        self.cost["direction_capture_bytes"] += saved.nbytes
        self.cost["direction_capture_seconds"] += time.perf_counter() - began
        return saved

    def finite(self, value, shape, name):
        self.cost["direction_validation_positions"] += value.size
        if value.dtype != np.dtype("float64") or value.shape != shape or not np.isfinite(value).all():
            raise ArithmeticError("finite_exact_direction_shape_" + name)

    def norm(self, value):
        self.cost["direction_norm_calls"] += 1
        self.cost["direction_norm_positions"] += value.size
        # Default: Euclidean for vectors, Frobenius for matrices; no SVD.
        result = float(np.linalg.norm(value))
        if not np.isfinite(result):
            raise ArithmeticError("finite_direction_norm")
        return result

    def dot(self, left, right):
        if left.ndim != 1 or right.shape != left.shape:
            raise ValueError("direction_dot_shape")
        self.cost["direction_dot_calls"] += 1
        self.cost["direction_scalar_multiplies"] += left.size
        return float(np.dot(left, right))

    def product(self, name, left, right):
        if left.ndim != 2 or right.ndim not in (1, 2) or left.shape[1] != right.shape[0]:
            raise ValueError("direction_product_shape")
        self.cost["direction_matmul_calls"] += 1
        self.cost["direction_scalar_multiplies"] += left.size * (right.shape[1] if right.ndim == 2 else 1)
        return self.keep(name, left @ right)

    def triangular(self, lower, rhs, transpose, name, progress):
        began = time.perf_counter()
        self.cost["direction_triangle_calls"] += 1
        solution = self.keep(name, np.zeros(75, dtype=np.float64))
        indices = range(74, -1, -1) if transpose else range(75)
        progress[name + "_completed_rows"] = 0
        try:
            for row in indices:
                if transpose:
                    partial = self.dot(lower[row + 1:, row], solution[row + 1:])
                else:
                    partial = self.dot(lower[row, :row], solution[:row])
                self.cost["direction_scalar_subtractions"] += 1
                self.cost["direction_scalar_divisions"] += 1
                solution[row] = (rhs[row] - partial) / lower[row, row]
                self.cost["direction_triangle_rows"] += 1
                progress[name + "_completed_rows"] += 1
                self.cost["direction_validation_positions"] += 1
                if not np.isfinite(solution[row]):
                    raise ArithmeticError("finite_direction_triangular_return")
        finally:
            self.cost["direction_triangle_seconds"] += time.perf_counter() - began
        return solution


def propose(matrix, gradient, qperp, cost, captured):
    """Return only a proposal and all partial costs, never an accepted parameter."""
    began, cpu = time.perf_counter(), time.process_time()
    cost["direction_attempts"] += 1
    op = DirectionOperations(cost, captured)
    event = {"status": "STOP_DIRECTION_FAILURE", "mu": MU, "tolerance": CHECK_TOLERANCE,
        "cached_gradient_is_exact": False, "interval_certificate": False,
        "stage": "validate_cache", "explicit_triangular_substitution": True}
    proposal = None
    try:
        op.finite(matrix, (75, 75), "saved_Hh_reducedGN_unsymmetrized")
        op.finite(gradient, (75,), "saved_horizontal_gradient")
        op.finite(qperp, (28, 25), "saved_Qperp")
        matrix = op.keep("original_Hh_reducedGN_unsymmetrized", matrix)
        gradient = op.keep("original_horizontal_gradient", gradient)
        qperp = op.keep("original_Qperp", qperp)
        cost["direction_elementwise_positions"] += matrix.size
        asymmetry = op.keep("antisymmetric_difference", matrix - matrix.T)
        matrix_norm = op.norm(matrix)
        event["asymmetry_norm"] = op.norm(asymmetry)
        event["original_matrix_norm"] = matrix_norm
        if event["asymmetry_norm"] > CHECK_TOLERANCE * (1 + matrix_norm):
            raise ArithmeticError("saved_GN_symmetry")
        cost["direction_elementwise_positions"] += 4 * matrix.size
        p = op.keep("regularized_P", (matrix + matrix.T) * 0.5 + MU * np.eye(75))
        op.finite(p, (75, 75), "regularized_P")
        event["stage"] = "cholesky"
        cost["direction_cholesky_calls"] += 1
        factor_started = time.perf_counter()
        try:
            raw_lower = np.linalg.cholesky(p)
        finally:
            cost["direction_cholesky_seconds"] += time.perf_counter() - factor_started
        lower = op.keep("raw_cholesky_L", raw_lower)
        op.finite(lower, (75, 75), "cholesky_L")
        cost["direction_validation_positions"] += 75
        if np.any(np.diag(lower) <= 0):
            raise ArithmeticError("positive_Cholesky_diagonal")
        reconstructed = op.product("LLt", lower, lower.T)
        cost["direction_elementwise_positions"] += p.size
        factor_residual = op.keep("factor_residual", p - reconstructed)
        p_norm = op.norm(p)
        event["P_norm"] = p_norm
        event["factor_backward"] = op.norm(factor_residual) / max(1.0, p_norm)
        if event["factor_backward"] > CHECK_TOLERANCE:
            raise ArithmeticError("Cholesky_reconstruction_residual")
        event["stage"] = "explicit_triangular_substitution"
        cost["direction_elementwise_positions"] += gradient.size
        rhs = op.keep("negative_gradient_rhs", -gradient)
        forward = op.triangular(lower, rhs, False, "forward_solution", event)
        raw = op.triangular(lower, forward, True, "uncapped_direction", event)
        product = op.product("P_uncapped_direction", p, raw)
        cost["direction_elementwise_positions"] += gradient.size
        residual = op.keep("direction_solve_residual", product + gradient)
        raw_norm, gradient_norm, residual_norm = op.norm(raw), op.norm(gradient), op.norm(residual)
        denominator = p_norm * raw_norm + gradient_norm
        event["solve_backward_denominator"] = denominator
        if not np.isfinite(denominator):
            raise ArithmeticError("finite_direction_backward_denominator")
        backward = residual_norm / denominator if denominator else (0.0 if residual_norm == 0 else float("inf"))
        raw_dot = op.dot(gradient, raw)
        event.update({"solve_backward": backward, "uncapped_norm": raw_norm,
            "gradient_norm": gradient_norm, "uncapped_gradient_dot": raw_dot})
        if not np.isfinite(backward) or backward > CHECK_TOLERANCE or raw_norm <= 0 or not np.isfinite(raw_dot) or raw_dot >= 0:
            raise ArithmeticError("finite_model_descent_direction_and_solve_residual")
        event["stage"] = "fixed_radius_and_chart"
        scale = 1.0 / raw_norm if raw_norm > 1.0 else 1.0
        cost["direction_elementwise_positions"] += raw.size
        capped = op.keep("capped_direction", raw * scale)
        capped_dot = op.dot(gradient, capped)
        event.update({"radius_scale": scale, "capped_norm": op.norm(capped), "gradient_dot": capped_dot})
        if not np.isfinite(capped_dot) or capped_dot >= 0 or event["capped_norm"] > 1 + CHECK_TOLERANCE:
            raise ArithmeticError("finite_capped_model_descent")
        cost["direction_kron_calls"] += 1
        cost["direction_kron_scalar_multiplies"] += qperp.size * 9
        tangent = op.keep("fixed_horizontal_T", np.kron(qperp, np.eye(3)))
        mapped = op.product("mapped_direction_vector", tangent, capped)
        proposal = op.keep("mapped_direction", mapped.reshape(28, 3))
        op.finite(proposal, (28, 3), "mapped_direction")
        event.update({"status": "PROPOSED_SINGLE_CACHED_DIRECTION", "stage": "returned_proposal",
            "chart": "original_Qperp_kron_I3_C_order", "new_predictive_fits": 0})
    except (ArithmeticError, ValueError, np.linalg.LinAlgError) as error:
        event["failure"] = repr(error)
        proposal = None
    finally:
        elapsed, process = time.perf_counter() - began, time.process_time() - cpu
        cost["direction_seconds"] += elapsed
        cost["direction_process_seconds"] += process
        event.update({"seconds": elapsed, "process_seconds": process})
    return proposal, event
