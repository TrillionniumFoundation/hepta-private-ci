"""Exact-rational bounds for retained x; no optimization or model calls."""
from fractions import Fraction as F
import math
from cold_support import require

Q = 1 << 24
LAMBDA = F(1, 1024)
LOWER = [F(-1)] * 24 + [F(1, 4)]
UPPER = [F(1)] * 24 + [F(3, 4)]


def ratio(value):
    return {"numerator_hex": hex(value.numerator), "denominator_hex": hex(value.denominator),
            "approximate_float_not_exact_bounds": float(value)}


def exact_bounds(phi, y, raw_x, parent, q):
    z = [min(hi, max(lo, v)) for v, lo, hi in zip(raw_x, LOWER, UPPER, strict=True)]
    residual = [sum((a * b for a, b in zip(row, z, strict=True)), F()) - target
                for row, target in zip(phi, y, strict=True)]
    gradient = [sum((row[j] * r for row, r in zip(phi, residual, strict=True)), F()) / 256
                + LAMBDA * (z[j] - parent[j]) for j in range(25)]
    normal_residual = [min(g, 0) if v == lo else max(g, 0) if v == hi else g
                       for v, g, lo, hi in zip(z, gradient, LOWER, UPPER, strict=True)]
    r2 = sum((v * v for v in normal_residual), F())
    r1 = sum(map(abs, normal_residual), F())
    strong_gap = r2 / (2 * LAMBDA)
    trace_bound = LAMBDA + sum((sum((a * a for a in row), F()) for row in phi), F()) / 256
    error = [b - a for a, b in zip(z, q, strict=True)]
    require(all(abs(e) <= F(1, 2 * Q) for e in error), "one exact nearest Q24 projection")
    require(all(e == 0 for e, v, lo, hi in zip(error, z, LOWER, UPPER, strict=True)
                if v in (lo, hi)), "grid-aligned boundary has zero projection displacement")
    error2 = sum((e * e for e in error), F())
    hessian_error = sum((sum((a * e for a, e in zip(row, error, strict=True)), F()) ** 2
                         for row in phi), F()) / 256 + LAMBDA * error2
    signed_delta = sum((g * e for g, e in zip(gradient, error, strict=True)), F()) + hessian_error / 2
    grid_gap = strong_gap + r1 / (2 * Q) + trace_bound * F(25, 8 * Q * Q)
    actual_error_gap = strong_gap + signed_delta
    require(0 <= actual_error_gap <= grid_gap, "exact strong-convexity/rounding bounds")
    objective = sum((r * r for r in residual), F()) / 512 + LAMBDA / 2 * sum(
        ((a - b) ** 2 for a, b in zip(z, parent, strict=True)), F())
    return {
        "strong_convexity_lambda": ratio(LAMBDA), "hessian_max_eigenvalue_upper_bound": ratio(trace_bound),
        "raw_clipped_to_box": z != raw_x, "exact_raw_primal_violation": ratio(max(
            [F()] + [lo - v for lo, v in zip(LOWER, raw_x)] + [v - hi for v, hi in zip(raw_x, UPPER)])),
        "exact_gradient_approximation": list(map(float, gradient)),
        "normal_cone_residual_l2_squared": ratio(r2), "normal_cone_residual_l1": ratio(r1),
        "continuous_objective_at_box_projection": ratio(objective),
        "continuous_gap_upper_bound": ratio(strong_gap),
        "continuous_distance_squared_upper_bound": ratio(r2 / (LAMBDA * LAMBDA)),
        "q24_actual_squared_displacement": ratio(error2),
        "q24_objective_minus_box_projected_raw_objective": ratio(signed_delta),
        "q24_objective": ratio(objective + signed_delta),
        "q24_gap_using_actual_displacement_upper_bound": ratio(actual_error_gap),
        "q24_gap_using_uniform_rounding_upper_bound": ratio(grid_gap),
        "q24_distance_squared_upper_bound": ratio(2 * r2 / (LAMBDA * LAMBDA) + 2 * error2),
        "continuous_optimum_unique": True, "integer_grid_optimality_claimed": False,
    }


def verify(phi, targets, solver, parent_q24, modules):
    common, box = modules["baseline_common"], modules["box_lsq"]
    common.feature_rows(phi, 256)
    common.target_values(targets, 256)
    common.theta_values(parent_q24)
    require(solver["schema"] == "hepta.learn.baselines.bvls-fit.v1"
            and solver["status"] == "NUMERIC_CANDIDATE_ONLY"
            and solver["solver_attempts"] == solver["solver_returns"] == 1
            and solver["fixed_generation_parent_q24"] == parent_q24
            and solver["targets"] == targets and solver["adoption_authority"] is False
            and solver["new_training_reader_calls"] == solver["new_hia_f0_calls"] == 0
            and solver["solver_arguments"] == {"method": "bvls", "lsq_solver": "exact", "tol": 1e-10,
                                               "max_iter": 500, "verbose": 0}, "original fixed one-solve return")
    phi64 = common.fraction_float64_rows(phi)
    require([[v.hex() for v in row] for row in phi64] == solver["phi_float64_hex"],
            "one original Fraction-to-binary64 conversion")
    raw = solver["raw_solver_result"]
    require(not box.has_nonfinite_token(raw), "finite retained raw solver fields")
    admitted = box.admit_solution(phi64, targets, [v / Q for v in parent_q24], raw["x"],
                                  raw["success"], raw["status"], raw["nit"])
    require(all(solver[k] == v for k, v in admitted.items())
            and admitted["status"] == "NUMERIC_CANDIDATE_ONLY", "same pure original numeric admission")
    x = [F.from_float(v) for v in raw["x"]]
    parent = [F(v, Q) for v in parent_q24]
    q = [F(v, Q) for v in solver["theta_q24"]]
    design64 = [[F.from_float(v) for v in row] for row in phi64]
    exact = exact_bounds(phi, targets, x, parent, q)
    binary = exact_bounds(design64, targets, x, parent, q)
    fun = common.finite_vector(raw["fun"], 281, "original augmented residual")
    expected = [(sum((a * b for a, b in zip(row, x, strict=True)), F()) - y) / 16
                for row, y in zip(design64, targets, strict=True)]
    expected += [(a - b) / 32 for a, b in zip(x, parent, strict=True)]
    errors = [abs(F.from_float(v) - e) for v, e in zip(fun, expected, strict=True)]
    require(max(errors) <= F(1, 10 ** 12), "recorded fun agrees with retained augmented design")
    require(type(raw["cost"]) is float and math.isfinite(raw["cost"])
            and abs(raw["cost"] - 0.5 * math.fsum(v * v for v in fun)) <= 1e-12,
            "recorded solver cost agrees with its retained residual")
    require(type(raw["active_mask"]) is list and len(raw["active_mask"]) == 25
            and all(type(v) in (int, float) and math.isfinite(v) and v in (-1, 0, 1)
                    for v in raw["active_mask"]), "active mask numeric shape; bool excluded")
    require(all((m != -1 or v == lo) and (m != 1 or v == hi)
                for m, v, lo, hi in zip(raw["active_mask"], x, LOWER, UPPER, strict=True)),
            "reported active boundaries agree with literal x")
    if raw["status"] == 3:
        unbounded = raw["unbounded_sol"]
        require(type(unbounded) is list and len(unbounded) == 4
                and unbounded[0] == raw["x"] and unbounded[2] == 25
                and raw["nit"] == 0 and raw["active_mask"] == [0] * 25,
                "retained unconstrained-optimum early return is internally consistent")
        singular = common.finite_vector(unbounded[3], 25, "retained design singular values")
        require(singular == sorted(singular, reverse=True) and singular[-1] >= 1 / 32 - 1e-12,
                "reported full rank agrees with the fixed ridge lower bound")
    discrepancy = F()
    for exact_row, binary_row in zip(phi, design64, strict=True):
        epsilon = sum((abs(a - b) for a, b in zip(exact_row[:24], binary_row[:24])), F())
        residual_bound = F(3, 4) + sum(map(abs, binary_row[:24]), F())
        discrepancy += (residual_bound * epsilon + epsilon * epsilon / 2) / 256
    return {
        "schema": "hepta.learn.bvls-cold-numeric-bound.v1", "raw_status": raw["status"],
        "raw_iterations": raw["nit"], "raw_message": raw["message"],
        "retained_float_kkt": solver["independent_kkt"], "raw_solver_optimality_diagnostic": raw["optimality"],
        "exact_original_features": exact,
        "exact_retained_binary64_features": binary,
        "uniform_design_objective_discrepancy_upper_bound": ratio(discrepancy),
        "max_exact_augmented_fun_discrepancy": ratio(max(errors)),
        "raw_fun_consistency_tolerance": "1e-12; diagnostic, not a solver backward-error theorem",
        "float_gate_is_not_an_exact_zero_gradient_proof": True,
        "bounds_use_exact_rationals_after_authenticated_native_weight_decoding": True,
        "new_solver_calls": 0, "new_Reader_calls": 0, "new_native_calls": 0,
        "Reader_quantization_utility_and_generalization_established": False,
    }
