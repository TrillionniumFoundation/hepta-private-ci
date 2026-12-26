"""Fixed-endpoint covariance-weighted output-head construction; no optimizer."""
import time
import numpy as np

DIMENSION = 128
VOCABULARY = 50304
TARGETS = 8
TRAIN_ROWS = 64
PROTECTION_ROWS = 32

def finite_matrix(value, shape, name):
    value = np.asarray(value, dtype=np.float64)
    if value.shape != shape or not np.isfinite(value).all():
        raise ValueError("invalid fixed input: " + name)
    return value

def max_abs(value):
    return float(np.max(np.abs(value))) if np.size(value) else 0.0

def energy(delta, train_hidden, covariance, epsilon):
    scores = delta @ train_hidden.T
    empirical = float(np.einsum("ij,ij->", scores, scores) / TRAIN_ROWS)
    norm_squared = float(np.einsum("ij,ij->", delta, delta))
    trace_empirical = float(np.einsum("ij,ij->", delta @ covariance, delta))
    return {"empirical_logit_mse": empirical,
            "trace_empirical_logit_mse": trace_empirical,
            "trace_identity_absolute_error": abs(empirical - trace_empirical),
            "frobenius_squared": norm_squared,
            "regularized_energy_twice": empirical + epsilon * norm_squared}

def construct_fixed_endpoint(train_hidden, target_hidden, protection_hidden,
                             endpoint, euclidean_right, settings):
    wall, cpu = time.perf_counter(), time.process_time()
    x = finite_matrix(train_hidden, (TRAIN_ROWS, DIMENSION), "train_hidden")
    h = finite_matrix(target_hidden, (TARGETS, DIMENSION), "target_hidden").T
    p = finite_matrix(protection_hidden, (PROTECTION_ROWS, DIMENSION), "protection_hidden").T
    d = finite_matrix(endpoint, (VOCABULARY, TARGETS), "fixed_endpoint")
    right_e = finite_matrix(euclidean_right, (TARGETS, DIMENSION), "euclidean_right")
    covariance = (x.T @ x) / TRAIN_ROWS
    trace = float(np.trace(covariance))
    if not np.isfinite(trace) or trace <= 0:
        raise ValueError("NONPOSITIVE_C_TRACE_REFUSED")
    epsilon = trace / DIMENSION
    if not np.isfinite(epsilon) or epsilon <= 0:
        raise ValueError("NONPOSITIVE_OR_NONFINITE_EPSILON_REFUSED")
    metric = covariance + epsilon * np.eye(DIMENSION)
    metric_eigenvalues = np.linalg.eigvalsh(metric)
    if metric_eigenvalues[0] <= 0:
        raise ValueError("NONPOSITIVE_METRIC_REFUSED")
    p_left, p_singular, _ = np.linalg.svd(p, full_matrices=True)
    relative = settings["svd_relative_rank_tolerance"]
    p_cutoff = relative * float(p_singular[0])
    p_rank = int(np.count_nonzero(p_singular > p_cutoff))
    if p_rank != PROTECTION_ROWS:
        raise ValueError("PROTECTION_FULL_COLUMN_RANK_REQUIRED")
    null_basis = p_left[:, p_rank:]
    u = null_basis.T @ h
    u_singular = np.linalg.svd(u, compute_uv=False)
    u_reference = max(float(np.linalg.norm(h, 2)), float(u_singular[0]))
    if np.count_nonzero(u_singular > relative * u_reference) != TARGETS:
        raise ValueError("PROJECTED_TARGET_FULL_COLUMN_RANK_REQUIRED")
    u_condition = float(u_singular[0] / u_singular[-1])
    if u_condition > settings["maximum_projected_condition"]:
        raise ValueError("PROJECTED_CONDITION_REFUSED")
    reduced_metric = null_basis.T @ metric @ null_basis
    cholesky = np.linalg.cholesky(reduced_metric)
    whitened = np.linalg.solve(cholesky, u)
    v_left, v_singular, v_right = np.linalg.svd(whitened, full_matrices=False)
    reduced_eigenvalues = np.linalg.eigvalsh(reduced_metric)
    v_reference = max(float(np.linalg.norm(h, 2)) / np.sqrt(reduced_eigenvalues[0]),
                      float(v_singular[0]))
    if np.count_nonzero(v_singular > relative * v_reference) != TARGETS:
        raise ValueError("WHITENED_TARGET_FULL_COLUMN_RANK_REQUIRED")
    v_condition = float(v_singular[0] / v_singular[-1])
    if v_condition > settings["maximum_whitened_condition"]:
        raise ValueError("WHITENED_CONDITION_REFUSED")
    v_plus = (v_right.T / v_singular) @ v_left.T
    right_q = v_plus @ np.linalg.solve(cholesky, null_basis.T)
    delta_e = d @ right_e
    delta_q = d @ right_q
    if not np.isfinite(delta_q).all() or not np.isfinite(delta_e).all():
        raise ValueError("NONFINITE_CONSTRUCTED_PATCH")
    difference = delta_q - delta_e
    values = {name: energy(a, x, covariance, epsilon)
              for name, a in [("euclidean", delta_e), ("weighted", delta_q),
                              ("difference", difference)]}
    ve, vq, vd = values["euclidean"], values["weighted"], values["difference"]
    identities = {
        "norm_13_absolute_error": abs(vq["frobenius_squared"] - ve["frobenius_squared"] - vd["frobenius_squared"]),
        "regularized_14_absolute_error": abs(ve["regularized_energy_twice"] - vq["regularized_energy_twice"] - vd["regularized_energy_twice"]),
        "empirical_15_absolute_error": abs(ve["empirical_logit_mse"] - vq["empirical_logit_mse"] - vd["empirical_logit_mse"] - 2 * epsilon * vd["frobenius_squared"]),
        "euclidean_orthogonality": float(np.einsum("ij,ij->", delta_e, difference)),
        "weighted_orthogonality": float(np.einsum("ij,ij->", delta_q @ metric, difference))}
    info = {
        "method": "fixed_D_cholesky_whitening_svd",
        "covariance_is_uncentered": True, "training_rows": TRAIN_ROWS,
        "trace_covariance": trace, "epsilon": epsilon,
        "protection_rank": p_rank, "null_dimension": int(null_basis.shape[1]),
        "protection_singular_values": p_singular.tolist(),
        "projected_target_singular_values": u_singular.tolist(),
        "whitened_target_singular_values": v_singular.tolist(),
        "projected_condition": u_condition, "whitened_condition": v_condition,
        "metric_eigenvalues": metric_eigenvalues.tolist(),
        "reduced_metric_eigenvalues": reduced_eigenvalues.tolist(),
        "metric_condition": float(metric_eigenvalues[-1] / metric_eigenvalues[0]),
        "reduced_metric_condition": float(reduced_eigenvalues[-1] / reduced_eigenvalues[0]),
        "weighted_target_equality_max": max_abs(delta_q @ h - d),
        "weighted_protection_equality_max": max_abs(delta_q @ p),
        "euclidean_target_equality_max": max_abs(delta_e @ h - d),
        "euclidean_protection_equality_max": max_abs(delta_e @ p),
        "right_target_equality_max": max_abs(right_q @ h - np.eye(TARGETS)),
        "right_protection_equality_max": max_abs(right_q @ p),
        "energy": values, "identities": identities,
        "full_patch_coordinates": int(delta_q.size),
        "gradient_calls": 0, "optimizer_calls": 0, "new_covariance_hidden_observations": 0,
        "wall_seconds": time.perf_counter() - wall,
        "cpu_seconds": time.process_time() - cpu,
        "floating_point_diagnostics_are_interval_bounds": False}
    arrays = {"C": covariance, "Q": metric, "N": null_basis,
              "G": reduced_metric, "U": u, "V": whitened, "K": whitened.T @ whitened,
              "D": d, "right_Q": right_q, "right_E": right_e}
    return delta_q, delta_e, arrays, info
