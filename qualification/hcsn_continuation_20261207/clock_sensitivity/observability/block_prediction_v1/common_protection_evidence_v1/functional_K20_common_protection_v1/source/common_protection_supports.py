"""Fixed whitening and one explicitly recorded member of 63 supports."""
import numpy as np

TOLERANCE = 2e-12


def whiten(original, gradient, op):
    lower, relative = original["lower"], gradient["relative"]
    v = op.keep("whitened_six_columns", np.zeros((75, 6), dtype=np.float64))
    for index in range(6):
        column = op.triangular(f"whiten_column{index}", lower, relative[:, index])
        op.assign(f"whiten_column{index}_assignment", v[:, index], column)
    reconstructed = op.mat("L_times_V", lower, v)
    residual = op.element("whitening_residual", "subtract", lambda: reconstructed - relative, 450)
    op.backward("whitening", residual, lower, v, relative)
    k = op.mat("raw_whitened_Gram", v.T, v)
    asymmetry = op.element("Gram_antisymmetry", "subtract", lambda: k - k.T, 36)
    norm, error = op.norm("Gram_norm", k), op.norm("Gram_asymmetry_norm", asymmetry)
    op.add("scalar_metadata_operations", 3)
    if error > TOLERANCE * (1 + norm):
        raise ArithmeticError("Gram_machine_symmetry_unresolved")
    summed = op.element("Gram_plus_transpose", "add", lambda: k + k.T, 36)
    symmetric = op.element("symmetric_Gram", "multiply", lambda: summed * .5, 36)
    kappa = float(op.array("maximum_Gram_diagonal", "maximum", lambda: np.max(np.diag(symmetric)), 6, "reduction_positions"))
    op.add("scalar_metadata_operations", 3)
    if kappa < 0:
        raise ArithmeticError("negative_Gram_diagonal_maximum")
    scale = kappa if kappa > 0 else 1.0
    scaled = op.element("scaled_Gram", "divide", lambda: symmetric / scale, 36)
    op.record.update({"status": "ORIGINAL_FACTOR_WHITENING_RETURNED", "raw_kappa": kappa,
        "positive_Gram_scale": scale, "metric": "original_L_Ltranspose", "new_Cholesky": 0,
        "interval_certificate": False})
    return {"V": v, "Kbar": scaled, "kappa": scale}


def support(mask, whitened, op):
    if not 1 <= mask <= 63:
        raise ValueError("exact nonempty six-item support required")
    indices = [i for i in range(6) if mask & (1 << i)]
    m, dim = len(indices), len(indices) + 1
    matrix = op.keep("KKT_matrix", np.zeros((dim, dim), dtype=np.float64))
    rhs = op.keep("KKT_rhs", np.zeros(dim, dtype=np.float64))
    block = op.array("support_Gram_block", "index_copy",
        lambda: whitened["Kbar"][np.ix_(indices, indices)], m * m, "index_copy_positions")
    op.assign("KKT_Gram_assignment", matrix[:m, :m], block)
    def frame():
        matrix[:m, m] = -1.0
        matrix[m, :m] = -1.0
        rhs[m] = -1.0
    op.call("KKT_fixed_constraint_assignment", "assignment", frame, 2 * m + 1, "assignment_positions")
    # Exactly one LAPACK invocation; all four actual returns precede tests.
    returned = op.call("support_lstsq", "kkt_lstsq",
        lambda: np.linalg.lstsq(matrix, rhs, rcond=None), dim * dim, "kkt_design_elements")
    solution, native_residual, native_rank, spectrum = [op.keep(name, value) for name, value in zip(
        ("KKT_solution", "KKT_returned_residual", "KKT_returned_rank", "KKT_spectrum"), returned)]
    for name, value in (("solution", solution), ("native_residual", native_residual),
                        ("rank", native_rank), ("spectrum", spectrum)):
        op.finite("KKT_" + name + "_finite", value)
    if solution.shape != (dim,) or spectrum.shape != (dim,) or native_rank.shape != () or native_residual.shape != (0,):
        raise ArithmeticError("complete_original_KKT_return_shapes")
    rank = int(native_rank)
    rcond_threshold = float(np.finfo(np.float64).eps * dim * spectrum[0])
    op.add("scalar_metadata_operations", 3)
    product = op.mat("KKT_actual_product", matrix, solution)
    residual = op.element("KKT_actual_residual", "subtract", lambda: product - rhs, dim)
    backward = op.backward("KKT", residual, matrix, solution, rhs, required=False)
    weights = solution[:m]
    total = float(op.array("raw_lambda_sum", "sum", lambda: np.sum(weights), m, "reduction_positions"))
    absolute = float(op.array("raw_lambda_absolute_sum", "absolute_sum",
        lambda: np.sum(np.abs(weights)), m, "reduction_positions"))
    op.add("input_validation_positions", m)
    op.add("scalar_metadata_operations", 8)
    checks = {"full_machine_rank": rank == dim, "backward": np.isfinite(backward) and backward <= TOLERANCE,
        "nonnegative_lambda_zero_tolerance": bool(np.all(weights >= 0)),
        "positive_sum": total > 0, "sum_near_one": abs(total - 1) <= TOLERANCE * (1 + absolute)}
    op.record.update({"mask": mask, "indices": indices, "machine_rank": rank, "dimension": dim,
        "default_rcond_threshold": rcond_threshold, "checks": checks, "raw_lambda_sum": total,
        "status": "INELIGIBLE_NUMERICAL_SUPPORT", "interval_certificate": False,
        "mathematical_infeasibility_claim": False, "predictive_fits": 0})
    if not all(checks.values()):
        return None
    normalized = op.element("normalized_support_lambda", "divide", lambda: weights / total, m)
    full = op.keep("full_six_lambda", np.zeros(6, dtype=np.float64))
    op.call("lambda_scatter", "assignment", lambda: full.__setitem__(indices, normalized), m, "assignment_positions")
    final_sum = float(op.array("normalized_lambda_sum", "sum", lambda: np.sum(full), 6, "reduction_positions"))
    op.add("scalar_metadata_operations", 3)
    if abs(final_sum - 1) > TOLERANCE * 2:
        raise ArithmeticError("normalized_lambda_machine_sum")
    w = op.mat("support_whitened_vector", whitened["V"], full)
    score = op.dot("support_squared_norm", w, w)
    if score < 0:
        raise ArithmeticError("negative_squared_norm_return")
    op.record.update({"status": "FEASIBLE_NUMERICAL_SUPPORT_RETURNED", "normalized_sum": final_sum, "score": score})
    return {"mask": mask, "lambda": full, "w": w, "score": score}
