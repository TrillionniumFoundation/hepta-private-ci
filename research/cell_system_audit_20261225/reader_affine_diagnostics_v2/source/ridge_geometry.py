"""Exact finite T1 summaries; never solves, calls or emulates a Reader."""
from fractions import Fraction as F

Q = 1 << 24
EPSILON = F(7, 4 * Q)
LAMBDA = F(1, 1024)


def require(value, message):
    if not value:
        raise ValueError(message)


def ratio(value):
    return {"numerator_hex": hex(value.numerator), "denominator_hex": hex(value.denominator),
            "approximate_float_not_exact_bound": float(value)}


def fraction(value):
    return F(int(value["numerator_hex"], 16), int(value["denominator_hex"], 16))


def mean(values):
    require(values, "nonempty exact mean")
    return sum(values, F()) / len(values)


def dot(a, b):
    return sum((x * y for x, y in zip(a, b, strict=True)), F())


def summarize(phi, targets, parent, candidate, raw_x, gap):
    require(len(phi) == len(targets) == 256 and all(len(row) == 25 for row in phi),
            "exact original T1 shape")
    require(all(row[-1] == 1 for row in phi) and set(targets) <= {0, 1},
            "bias one, binary T1 targets")
    require(all(abs(a - b) <= F(1, 2 * Q) for a, b in zip(candidate, raw_x, strict=True)),
            "actual Q24 nearest-grid displacement")
    pp = [dot(row, parent) for row in phi]
    pq = [dot(row, candidate) for row in phi]
    require(all(0 <= p <= 1 for p in pp + pq), "source-domain affine probability")
    bp, bq = [mean([(p - y) ** 2 for p, y in zip(pred, targets, strict=True)])
              for pred in (pp, pq)]
    gain = bp - bq
    delta = [a - b for a, b in zip(candidate, parent, strict=True)]
    penalty = LAMBDA * dot(delta, delta)
    geometry = ridge_geometry(phi, parent, candidate, raw_x, targets)
    return {
        "epsilon_reader_probability": ratio(EPSILON),
        "one_head_brier_difference_upper_bound": ratio(2 * EPSILON),
        "two_head_gain_difference_upper_bound": ratio(4 * EPSILON),
        "raw_float_to_q24_uniform_affine_score_bound": ratio(F(5, 8 * Q)),
        "raw_float_to_q24_actual_affine_score_bound_max": ratio(max(
            abs(dot(row, [a - b for a, b in zip(candidate, raw_x, strict=True)]))
            for row in phi)),
        "raw_float_to_reader_uniform_probability_bound": ratio(F(19, 8 * Q)),
        "T1_affine_micro_brier_parent": ratio(bp),
        "T1_affine_micro_brier_candidate": ratio(bq),
        "T1_affine_micro_gain": ratio(gain),
        "T1_source_conditional_reader_gain_interval": {
            "lower": ratio(gain - 4 * EPSILON), "upper": ratio(gain + 4 * EPSILON)},
        "T1_gap_based_source_conditional_reader_gain_lower_bound":
            ratio(penalty - 2 * gap - 4 * EPSILON),
        "original_q24_objective_gap_upper_bound": ratio(gap),
        "T1_source_conditional_integer_ridge_grid_gap_upper_bound": ratio(gap + 2 * EPSILON),
        "integer_grid_exact_optimality_claimed": False,
        "lambda_squared_parameter_displacement": ratio(penalty),
        "parent_affine_margins": margins(pp, targets),
        "candidate_affine_margins": margins(pq, targets),
        "parent_candidate_affine_rms_squared_change": ratio(mean(
            [(b - a) ** 2 for a, b in zip(pp, pq, strict=True)])),
        "ridge_geometry": geometry,
        "actual_T1_Reader_outputs_observed": False,
        "V1_generalization_inferred": False,
    }


def margins(pred, targets):
    margin = [p - F(1, 2) for p in pred]
    ambiguous = sum(p - EPSILON < F(1, 2) <= p + EPSILON for p in pred)
    return {
        "minimum_probability": ratio(min(pred)), "maximum_probability": ratio(max(pred)),
        "mean_margin": ratio(mean(margin)), "mean_squared_margin": ratio(mean([m * m for m in margin])),
        "mean_absolute_margin": ratio(mean(list(map(abs, margin)))),
        "minimum_absolute_margin": ratio(min(map(abs, margin))),
        "count_ambiguous_under_reader_error": ambiguous,
        "micro_accuracy_difference_upper_bound": ratio(F(ambiguous, len(pred))),
        "affine_micro_accuracy": ratio(F(sum((p >= F(1, 2)) == bool(y)
                                              for p, y in zip(pred, targets, strict=True)), len(pred))),
        "mean_signed_label_margin": ratio(mean(
            [(2 * y - 1) * m for y, m in zip(targets, margin, strict=True)])),
        "these_are_affine_diagnostics_not_actual_Reader_predictions": True,
    }


def ridge_geometry(phi, parent, candidate, raw_x, targets):
    z = [row[:24] for row in phi]
    mu = [mean([row[j] for row in z]) for j in range(24)]
    a_diag = [mean([row[j] ** 2 for row in z]) for j in range(24)]
    trace_a = sum(a_diag, F())
    mean2 = dot(mu, mu)
    trace_cov = trace_a - mean2
    trace_s = trace_a - mean2 / (1 + LAMBDA)
    require(0 <= trace_cov <= trace_s <= trace_a, "PSD Schur trace order")
    residual_parent = [F(y) - dot(row, parent) for y, row in zip(targets, phi, strict=True)]
    d = mean(residual_parent)
    c = [mean([row[j] * r for row, r in zip(z, residual_parent, strict=True)]) for j in range(24)]
    h = [v - m * d / (1 + LAMBDA) for v, m in zip(c, mu, strict=True)]
    delta_raw = [a - b for a, b in zip(raw_x, parent, strict=True)]
    shift = [dot(row, delta_raw) for row in phi]
    normal_residual = [
        mean([row[j] * (m - r) for row, m, r in zip(phi, shift, residual_parent, strict=True)])
        + LAMBDA * delta_raw[j] for j in range(25)]
    eta = trace_s / 24
    return {
        "moment_domain": "all256 original T1 rows, micro weights; no V1/E",
        "nonbias_features": 24, "bias_feature": 1, "original_lambda": ratio(LAMBDA),
        "mean_nonbias": list(map(ratio, mu)), "second_moment_diagonal": list(map(ratio, a_diag)),
        "trace_A": ratio(trace_a), "mean_vector_squared_norm": ratio(mean2),
        "trace_centered_covariance": ratio(trace_cov),
        "trace_bias_eliminated_S": ratio(trace_s),
        "hessian_max_eigenvalue_upper_bound": ratio(1 + LAMBDA + trace_a),
        "nonbias_direction_shrink_operator_norm_upper_bound_from_A":
            ratio(trace_a / (trace_a + LAMBDA)),
        "nonbias_direction_shrink_operator_norm_upper_bound_from_S":
            ratio(trace_s / (trace_s + LAMBDA)),
        "comparison_keeps_original_bias_penalty_and_drops_only_nonbias_ridge": True,
        "coordinatewise_OLS_shrink_claimed": False,
        "box_inactive_required_for_linear_normal_equation_solution": True,
        "parent_residual_mean_d": ratio(d), "bias_eliminated_rhs_h": list(map(ratio, h)),
        "retained_raw_normal_equation_residual_linf": ratio(max(map(abs, normal_residual))),
        "suggested_T1_only_common_feature_scale_eta": ratio(eta),
        "suggested_T1_only_nonbias_lambda": ratio(LAMBDA * eta),
        "suggested_rule_has_not_been_fitted_or_validated": True,
        "new_solver_calls": 0,
        "candidate_bias_change": ratio(candidate[-1] - parent[-1]),
        "target_counts": {"0": targets.count(0), "1": targets.count(1)},
    }

