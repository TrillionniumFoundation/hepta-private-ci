"""Masked FP64-dyadic increment ridge and block full-batch GD.

No checkpoint or evaluation split is accessed here. Torch is passed explicitly.
Numerical failure aborts the entire fit: no grid deletion or optimizer fallback.
"""
from fractions import Fraction
import hashlib
import math
import time

GAMMA_EXPONENTS = (-20, -16, -12, -8, -4, 0)
TIE_TOL = 2.0 ** -44
CLIP_DELTA = 2.0 ** -15
SOLVE_BACKWARD_TOL = 2.0 ** -36
LEVERAGE_ABS_TOL = 2.0 ** -30
MIN_LOO_DENOM = 2.0 ** -22
GD_MONOTONE_TOL = 2.0 ** -40
GD_STEPS = 512
GD_SNAPSHOTS = (128, 512)
PERMUTATION_NAMESPACE = "hepta-head-ridge-permutation-v1:20261230:row:"


def require(ok, message):
    if not ok:
        raise ArithmeticError(message)


def exact(value):
    return Fraction.from_float(float(value))


def serial_fraction(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def directed(value, upward):
    result = float(value)
    require(math.isfinite(result), "finite directed binary64 conversion")
    if upward and exact(result) < value:
        result = math.nextafter(result, math.inf)
    if not upward and exact(result) > value:
        result = math.nextafter(result, -math.inf)
    require((exact(result) >= value) if upward else (exact(result) <= value), "directed rounding order")
    return result


def identity(torch, value):
    raw = value.detach().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes()
    return {"shape": list(value.shape), "dtype": str(value.dtype), "device": str(value.device),
            "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def finite(torch, value, label):
    require(bool(torch.isfinite(value).all()), "finite " + label)


def group_masks(lengths, columns):
    result, start = [], 0
    while start < columns:
        active = tuple(i for i, length in enumerate(lengths) if start < length)
        if not active:
            break
        end = min(columns, min(lengths[i] for i in active))
        result.append((start, end, active))
        start = end
    return result, start


def prepare(torch, h, target, lengths, theta0, counts):
    """Frozen D_f and rounded r_f, rather than rational D_r, define the objective."""
    n, width = h.shape
    columns = target.shape[1]
    require(n >= 2 and target.shape[0] == n and theta0.shape == (width + 1, columns)
            and lengths.shape == (n,), "bounded design shapes")
    require(lengths.dtype == torch.int64 and lengths.device.type == "cpu" and not lengths.requires_grad,
            "frozen CPU int64 lengths; no fractional or silently converted mask")
    for name, tensor in (("h", h), ("target", target), ("theta0", theta0)):
        require(tensor.dtype == torch.float64 and tensor.device.type == "cpu" and not tensor.requires_grad,
                "frozen CPU float64 " + name)
        finite(torch, tensor, name)
    li = tuple(int(x) for x in lengths.tolist())
    require(all(0 < length <= columns for length in li), "positive valid lengths")
    require(bool(((target >= -1) & (target <= 1)).all()), "PCM target support")
    X = torch.cat((h.clone(), torch.ones((n, 1), dtype=torch.float64)), dim=1)
    rational_weights = tuple(Fraction(1, n * length) for length in li)
    float_weights = tuple(float(value) for value in rational_weights)
    dyadic_weights = tuple(exact(value) for value in float_weights)
    weights = torch.tensor(float_weights, dtype=torch.float64)
    mask = torch.arange(columns)[None, :] < lengths[:, None]
    clipped = target.clamp(-1 + CLIP_DELTA, 1 - CLIP_DELTA)
    t = torch.atanh(clipped)
    base = X @ theta0
    residual_target = t - base
    finite(torch, residual_target, "rounded increment target")
    counts["target_atanh_elements"] += n * columns
    row_norms = [sum((exact(v) ** 2 for v in row), Fraction()) for row in X.tolist()]
    counts["exact_trace_row_square_terms"] += n * (width + 1)
    groups, supported = group_masks(li, columns)
    prepared_groups = []
    for start, end, active in groups:
        d = torch.zeros(n, dtype=torch.float64)
        d[list(active)] = weights[list(active)]
        tau_f = sum((dyadic_weights[i] * row_norms[i] for i in active), Fraction())
        tau_r = sum((rational_weights[i] * row_norms[i] for i in active), Fraction())
        require(tau_f > 0, "positive dyadic trace including bias")
        gram = X.T @ (d[:, None] * X)
        symmetry_error = float((gram - gram.T).abs().max())
        gram = (gram + gram.T) * 0.5
        rhs = X.T @ (d[:, None] * residual_target[:, start:end])
        finite(torch, gram, "Gram"); finite(torch, rhs, "ridge RHS")
        counts["Gram_formations"] += 1
        prepared_groups.append({"start": start, "end": end, "active": active, "d": d, "tau_f": tau_f,
            "tau_r": tau_r, "tau_up": directed(tau_f, True), "gram": gram, "rhs": rhs,
            "Gram_symmetry_error": symmetry_error})
    data = {"X": X, "target": target, "lengths": lengths, "theta0": theta0, "weights": weights,
        "mask": mask, "t": t, "base": base, "r": residual_target, "groups": prepared_groups,
        "supported_columns": supported, "shape": (n, width + 1, columns), "counts": counts}
    report = {"shape": list(data["shape"]), "target": identity(torch, target), "design": identity(torch, X),
        "theta0": identity(torch, theta0), "t_FP64": identity(torch, t), "baseline_matmul_FP64": identity(torch, base),
        "increment_target_r_FP64": identity(torch, residual_target), "D_FP64": identity(torch, weights),
        "exact_original_weights": [serial_fraction(x) for x in rational_weights],
        "exact_frozen_dyadic_weights": [serial_fraction(x) for x in dyadic_weights],
        "weight_absolute_quantization_error_max": serial_fraction(max(abs(a - b) for a, b in zip(rational_weights, dyadic_weights))),
        "valid_clip_count": int(((target != clipped) & mask).sum()),
        "all_coordinates_clip_count": int((target != clipped).sum()),
        "valid_clip_max_abs": float(((target - clipped).abs() * mask).max()),
        "supported_columns": supported, "unsupported_columns_retained_from_prior": columns - supported,
        "mask_groups": len(prepared_groups), "actual_convex_objective_data": "frozen X, dyadic D_f and rounded r_f; not rational D_r",
        "LOO_scope": "conditional head-only LOO with fixed globally TRAIN-derived X, theta0, lambda and D; selected minimum is optimistic, not independent CV"}
    return data, report


def bounds(group, gamma):
    lam = directed(gamma * group["tau_f"], True)
    step = directed(Fraction(1, 2) / (exact(group["tau_up"]) + exact(lam)), False)
    require(lam > 0 and step > 0, "positive ridge and GD step")
    return lam, step


def objective(torch, data, delta, lambdas):
    data["counts"]["surrogate_objective_forward_calls"] += 1
    residual = data["X"] @ delta - data["r"]
    data_term = ((residual * residual) * data["mask"] * data["weights"][:, None]).sum()
    penalty = ((delta * delta) * lambdas[None, :]).sum()
    return data_term + penalty


def numeric_residual(torch, A, delta, rhs):
    residual = A @ delta - rhs
    rn = float(torch.linalg.vector_norm(residual))
    scale = float(torch.linalg.vector_norm(A)) * float(torch.linalg.vector_norm(delta)) + float(torch.linalg.vector_norm(rhs))
    relative = rn / scale if scale else rn
    require(math.isfinite(relative), "finite solve backward error")
    return {"residual_Frobenius": rn, "scaled_backward_error": relative,
            "residual_is_floating_diagnostic_not_interval_certificate": True}


def solve_one(torch, data, gamma, counts, with_loo):
    n, width, columns = data["shape"]
    delta = torch.zeros((width, columns), dtype=torch.float64)
    lambdas, steps = torch.zeros(columns, dtype=torch.float64), torch.zeros(columns, dtype=torch.float64)
    loo_squared = torch.zeros(n, dtype=torch.float64)
    report = []
    for group in data["groups"]:
        start, end = group["start"], group["end"]
        lam, step = bounds(group, gamma)
        lambdas[start:end], steps[start:end] = lam, step
        A = group["gram"] + lam * torch.eye(width, dtype=torch.float64)
        factor, info = torch.linalg.cholesky_ex(A, check_errors=False)
        counts["Cholesky_factorizations"] += 1
        require(int(info) == 0, "positive definite factorization; no fallback")
        solved = torch.cholesky_solve(group["rhs"], factor)
        counts["linear_solve_calls"] += 1
        finite(torch, solved, "direct delta")
        check = numeric_residual(torch, A, solved, group["rhs"])
        require(check["scaled_backward_error"] <= SOLVE_BACKWARD_TOL, "declared direct residual qualification")
        delta[:, start:end] = solved
        row = {"columns": [start, end], "active_rows": list(group["active"]),
            "tau_dyadic_exact": serial_fraction(group["tau_f"]), "tau_rational_reference_exact": serial_fraction(group["tau_r"]),
            "tau_up_hex": group["tau_up"].hex(), "lambda_hex": lam.hex(), "step_down_hex": step.hex(),
            "condition_upper_bound": serial_fraction(1 + group["tau_f"] / exact(lam)),
            "condition_bound_scope": "exact dyadic X/D_f/lambda objective, not a certificate for rounded Gram or BLAS",
            "Gram_symmetry_error": group["Gram_symmetry_error"], **check}
        if with_loo:
            inverse_times_Xt = torch.cholesky_solve(data["X"].T, factor)
            counts["linear_solve_calls"] += 1
            leverage = group["d"] * (data["X"] * inverse_times_Xt.T).sum(dim=1)
            denominator = 1 - leverage
            active = list(group["active"])
            minimum = float(denominator[active].min())
            bound = float(gamma / (1 + gamma))
            require(math.isfinite(minimum) and minimum > MIN_LOO_DENOM and minimum + LEVERAGE_ABS_TOL >= bound,
                    "fixed positive hat-LOO denominator qualification")
            fitted_increment = data["X"] @ solved
            deleted_increment = data["r"][:, start:end] - (data["r"][:, start:end] - fitted_increment) / denominator[:, None]
            prediction = torch.tanh(data["base"][:, start:end] + deleted_increment)
            counts["hat_LOO_tanh_elements"] += n * (end - start)
            finite(torch, prediction, "LOO reconstruction")
            loss = (prediction - data["target"][:, start:end]).square().sum(dim=1)
            loo_squared[active] += loss[active]
            counts["hat_LOO_scored_coordinates"] += len(active) * (end - start)
            row.update(LOO_denominator_min=minimum, LOO_denominator_mathematical_bound=bound,
                       LOO_leverage_max=float(leverage[active].max()))
        report.append(row)
    value = float(objective(torch, data, delta, lambdas))
    require(math.isfinite(value), "finite surrogate objective")
    score = float((loo_squared / data["lengths"]).mean()) if with_loo else None
    require(score is None or math.isfinite(score), "finite fixed-grid LOO score")
    return delta, lambdas, steps, {"gamma": serial_fraction(gamma), "gamma_hex": float(gamma).hex(),
        "LOO_masked_PCM_MSE": score, "surrogate_J": value, "delta_Frobenius": float(torch.linalg.vector_norm(delta)),
        "delta_max_abs": float(delta.abs().max()), "groups": report}


def choose_grid(scores):
    require(len(scores) == len(GAMMA_EXPONENTS) and all(math.isfinite(x) for x in scores), "complete finite fixed grid")
    minimum = min(scores)
    return max(i for i, value in enumerate(scores) if value <= minimum + TIE_TOL)


def grid(torch, data, counts):
    solutions, reports = [], []
    for exponent in GAMMA_EXPONENTS:
        gamma = Fraction(2) ** exponent
        solved = solve_one(torch, data, gamma, counts, True)
        solutions.append(solved[:3]); reports.append(solved[3])
    selected = choose_grid([row["LOO_masked_PCM_MSE"] for row in reports])
    return solutions[selected], {"grid": reports, "selected_index": selected,
        "selected_gamma": serial_fraction(Fraction(2) ** GAMMA_EXPONENTS[selected]),
        "tie_tolerance_hex": TIE_TOL.hex(), "tie_rule": "largest gamma within 2^-44 of minimum LOO MSE"}


def constant(torch, data):
    result = data["theta0"].clone()
    clip_count = 0
    for group in data["groups"]:
        start, end = group["start"], group["end"]
        d = group["d"]
        mean = (d[:, None] * data["target"][:, start:end]).sum(dim=0) / d.sum()
        clipped = mean.clamp(-1 + CLIP_DELTA, 1 - CLIP_DELTA)
        clip_count += int((mean != clipped).sum())
        result[:, start:end] = 0
        result[-1, start:end] = torch.atanh(clipped)
        data["counts"]["constant_atanh_elements"] += end - start
    finite(torch, result, "constant head")
    return result, {"valid_coordinate_mean_clip_count": clip_count,
        "constant_definition": "FP64 D_f-weighted original PCM mean, clipped then atanh; unsupported columns retain entire theta0",
        "mathematical_PCM_optimum_is_not_claimed_bit_exact_after_float_reductions": True}


def permutation(n):
    result = sorted(range(n), key=lambda i: (hashlib.sha256((PERMUTATION_NAMESPACE + str(i)).encode()).hexdigest(), i))
    require(result != list(range(n)), "declared permutation is nonidentity")
    return result


def matched_gd(torch, data, lambdas, steps, direct, counts):
    delta = torch.zeros_like(data["theta0"], requires_grad=True)
    snapshots, trajectory = {}, []
    previous = math.inf
    markers = {0, 1, 2, 4, 8, 16, 32, 64, 128, 256, 512}
    for completed in range(GD_STEPS):
        loss = objective(torch, data, delta, lambdas)
        value = float(loss.detach())
        require(math.isfinite(value) and value <= previous + GD_MONOTONE_TOL * max(1.0, abs(previous)),
                "fixed-step GD finite/nonincreasing objective qualification")
        if completed in markers:
            trajectory.append({"step": completed, "surrogate_J": value})
        gradient, = torch.autograd.grad(loss, delta, create_graph=False, retain_graph=False)
        counts["full_batch_autograd_steps"] += 1
        finite(torch, gradient, "full-batch GD gradient")
        with torch.no_grad():
            updated = delta - steps[None, :] * gradient
        finite(torch, updated, "full-batch GD iterate")
        delta = updated.detach().requires_grad_(True)
        previous = value
        if completed + 1 in GD_SNAPSHOTS:
            snapshots[completed + 1] = delta.detach().clone()
    final = float(objective(torch, data, delta.detach(), lambdas))
    require(math.isfinite(final) and final <= previous + GD_MONOTONE_TOL * max(1.0, abs(previous)), "final GD monotone gate")
    trajectory.append({"step": 512, "surrogate_J": final})
    direct_J = float(objective(torch, data, direct, lambdas))
    reports = {}
    for step, candidate in snapshots.items():
        j = float(objective(torch, data, candidate, lambdas))
        reports[str(step)] = {"surrogate_J": j, "numeric_J_minus_direct": j - direct_J,
            "delta_distance_to_direct_Frobenius": float(torch.linalg.vector_norm(candidate - direct)),
            "delta_Frobenius": float(torch.linalg.vector_norm(candidate)), "delta_max_abs": float(candidate.abs().max())}
    return snapshots, {"algorithm": "block-preconditioned full-batch autograd gradient descent; one fixed 512-step trajectory",
        "objective_has_half_factor": False, "initial_delta": "all positive zero", "momentum": 0,
        "batch_rows": data["shape"][0], "early_stopping": False, "trajectory": trajectory, "snapshots": reports,
        "full_backbone_backpropagation": False, "finite_budget_gap_is_not_inaccessibility_claim": True}


def fit(torch, h, target, lengths, theta0, counts):
    started, cpu = time.monotonic(), time.process_time()
    data, preparation = prepare(torch, h, target, lengths, theta0, counts)
    (direct, lambdas, steps), grid_report = grid(torch, data, counts)
    solve_wall, solve_cpu = time.monotonic() - started, time.process_time() - cpu
    gd_started, gd_cpu = time.monotonic(), time.process_time()
    gd, gd_report = matched_gd(torch, data, lambdas, steps, direct, counts)
    gd_wall, gd_seconds = time.monotonic() - gd_started, time.process_time() - gd_cpu
    constant_head, constant_report = constant(torch, data)
    order = permutation(h.shape[0])
    permuted_data, permuted_preparation = prepare(torch, h[order], target, lengths, theta0, counts)
    gamma = Fraction(2) ** GAMMA_EXPONENTS[grid_report["selected_index"]]
    permuted, _, _, permuted_report = solve_one(torch, permuted_data, gamma, counts, False)
    candidates = {"zero": torch.zeros_like(theta0), "constant": constant_head,
        "direct": theta0 + direct, "GD128": theta0 + gd[128], "GD512": theta0 + gd[512], "permuted": theta0 + permuted}
    for name, value in candidates.items():
        finite(torch, value, "actual FP64 payload " + name)
        if name != "zero":
            value[:, data["supported_columns"]:] = theta0[:, data["supported_columns"]:]
            require(identity(torch, value[:, data["supported_columns"]:]) == identity(torch, theta0[:, data["supported_columns"]:]),
                    "unsupported columns preserve exact prior words")
    report = {"preparation": preparation, "grid": grid_report, "GD": gd_report, "constant": constant_report,
        "permuted": {"row_indices": order, "targets_and_lengths_permuted": False, "gamma_reselected": False,
            "lambda_recomputed_from_permuted_design_trace": True, "preparation": permuted_preparation, "solve": permuted_report},
        "direct_grid_and_preparation_wall_seconds": solve_wall, "direct_grid_and_preparation_CPU_seconds": solve_cpu,
        "GD_wall_seconds": gd_wall, "GD_CPU_seconds": gd_seconds,
        "total_fit_wall_seconds": time.monotonic() - started, "total_fit_CPU_seconds": time.process_time() - cpu,
        "candidate_theta_identities": {name: identity(torch, value) for name, value in candidates.items()},
        "real_tanh_NDU_global_optimum_claimed": False, "head_LOO_population_generalization_claimed": False}
    return candidates, report


def new_counts():
    return {name: 0 for name in ("target_atanh_elements", "exact_trace_row_square_terms", "Gram_formations",
        "Cholesky_factorizations", "linear_solve_calls", "hat_LOO_scored_coordinates", "hat_LOO_tanh_elements",
        "constant_atanh_elements", "surrogate_objective_forward_calls", "full_batch_autograd_steps")}
