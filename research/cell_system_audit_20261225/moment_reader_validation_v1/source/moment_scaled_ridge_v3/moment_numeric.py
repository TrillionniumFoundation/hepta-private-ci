"""New T1-only diagonal-ridge objective and exact bounds; no scientific calls."""
from fractions import Fraction as F
import math

Q = 1 << 24
WIDTH = 25
METHOD = "T1_schur_moment_ridge_v1"
BIAS_LAMBDA = F(1, 1024)
MAX_GAP = F(1, 1 << 30)
LOWER = [F(-1)] * 24 + [F(1, 4)]
UPPER = [F(1)] * 24 + [F(3, 4)]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def ratio(value):
    return {"numerator_hex": hex(value.numerator), "denominator_hex": hex(value.denominator),
            "approximate_float_not_exact_bound": float(value)}


def dot(a, b):
    return sum((x * y for x, y in zip(a, b, strict=True)), F())


def mean(values):
    require(len(values) == 256, "fixed original whole T1 population")
    return sum(values, F()) / 256


def inputs(phi, y, parent_q24):
    require(type(phi) is list and len(phi) == 256
            and all(type(row) is list and len(row) == WIDTH for row in phi), "exact 256 by 25")
    for row in phi:
        require(all(type(v) is F for v in row) and row[-1] == 1
                and all(abs(v) <= F(Q // 48, 2 * Q) for v in row[:24])
                and sum(map(abs, row[:24]), F()) <= F(1, 4), "original affine domain")
    require(type(y) is list and len(y) == 256
            and all(type(v) is int and v in (0, 1) for v in y), "original T1 binary targets")
    require(type(parent_q24) is list and len(parent_q24) == WIDTH
            and all(type(v) is int and lo * Q <= v <= hi * Q
                    for v, lo, hi in zip(parent_q24, LOWER, UPPER, strict=True)), "original parent box")


def scale_from_T1(phi):
    """Uses X only, no target or validation argument."""
    mu = [mean([row[j] for row in phi]) for j in range(24)]
    trace_a = mean([dot(row[:24], row[:24]) for row in phi])
    mean2 = dot(mu, mu)
    trace_cov = trace_a - mean2
    trace_s = trace_a - mean2 / (1 + BIAS_LAMBDA)
    require(0 <= trace_cov <= trace_s <= trace_a, "PSD Schur trace order")
    eta = trace_s / 24
    diagonal = [eta * BIAS_LAMBDA] * 24 + [BIAS_LAMBDA]
    return diagonal, {
        "schema": "hepta.learn.T1-schur-scale.v1", "method": METHOD,
        "trace_A": ratio(trace_a), "mean_nonbias_squared_norm": ratio(mean2),
        "trace_centered_covariance": ratio(trace_cov), "trace_S": ratio(trace_s),
        "eta": ratio(eta), "lambda_nonbias": ratio(diagonal[0]),
        "lambda_bias": ratio(BIAS_LAMBDA), "targets_or_V1_used_for_scale": False,
        "eta_zero_is_explicit_noop_not_bias_optimality": True,
    }


def project_raw(raw):
    require(type(raw) is list and len(raw) == WIDTH
            and all(type(x) is float and math.isfinite(x) for x in raw), "finite raw binary64 vector")
    out = []
    for value, lo, hi in zip(raw, LOWER, UPPER, strict=True):
        rational = F.from_float(value) * Q
        floor, rem = divmod(rational.numerator, rational.denominator)
        twice = 2 * rem
        rounded = floor if twice < rational.denominator else floor + 1 if twice > rational.denominator else floor + (floor & 1)
        out.append(min(int(hi * Q), max(int(lo * Q), rounded)))
    return out


def exact_bounds(phi, y, parent_q24, diagonal, raw, q24):
    require(len(diagonal) == WIDTH and all(type(v) is F and v > 0 for v in diagonal),
            "strictly positive new diagonal ridge")
    parent, raw_x, q = ([F(v, Q) for v in parent_q24],
                        [F.from_float(v) for v in raw], [F(v, Q) for v in q24])
    z = [min(hi, max(lo, x)) for x, lo, hi in zip(raw_x, LOWER, UPPER, strict=True)]
    residual = [dot(row, z) - target for row, target in zip(phi, y, strict=True)]
    gradient = [mean([row[j] * r for row, r in zip(phi, residual, strict=True)])
                + diagonal[j] * (z[j] - parent[j]) for j in range(WIDTH)]
    normal = [min(g, 0) if x == lo else max(g, 0) if x == hi else g
              for x, g, lo, hi in zip(z, gradient, LOWER, UPPER, strict=True)]
    strong = min(diagonal)
    r2, r1 = dot(normal, normal), sum(map(abs, normal), F())
    gap_z = r2 / (2 * strong)
    e = [a - b for a, b in zip(q, z, strict=True)]
    require(all(abs(v) <= F(1, 2 * Q) for v in e), "one bounded nearest Q24 projection")
    require(all(d == 0 for d, x, lo, hi in zip(e, z, LOWER, UPPER, strict=True)
                if x in (lo, hi)), "active box face is grid aligned")
    hessian_e = mean([dot(row, e) ** 2 for row in phi]) + dot(diagonal, [v * v for v in e])
    signed_delta = dot(gradient, e) + hessian_e / 2
    lmax = max(diagonal) + mean([dot(row, row) for row in phi])
    gap_q = gap_z + signed_delta
    uniform = gap_z + r1 / (2 * Q) + F(25, 8 * Q * Q) * lmax
    require(0 <= gap_q <= uniform, "exact signed-displacement bounds")
    objective_z = mean([v * v for v in residual]) / 2 + dot(
        diagonal, [(a - b) ** 2 for a, b in zip(z, parent, strict=True)]) / 2
    objective_p = mean([(dot(row, parent) - target) ** 2 for row, target in zip(phi, y, strict=True)]) / 2
    return {
        "schema": "hepta.learn.diagonal-ridge-exact-bounds.v1", "method": METHOD,
        "strong_convexity_min_diagonal": ratio(strong),
        "hessian_max_eigenvalue_upper_bound": ratio(lmax),
        "hessian_trace": ratio(mean([dot(row, row) for row in phi]) + sum(diagonal, F())),
        "normal_residual_l2_squared": ratio(r2), "normal_residual_l1": ratio(r1),
        "normal_residual_linf": ratio(max(map(abs, normal))),
        "continuous_gap_at_clipped_raw_upper_bound": ratio(gap_z),
        "continuous_distance_at_clipped_raw_squared_upper_bound": ratio(r2 / (strong * strong)),
        "raw_was_clipped_for_exact_analysis": z != raw_x,
        "raw_primal_violation": ratio(max([F()] + [lo - x for x, lo in zip(raw_x, LOWER)]
                                          + [x - hi for x, hi in zip(raw_x, UPPER)])),
        "q24_projection_squared_displacement": ratio(dot(e, e)),
        "q24_objective_minus_clipped_raw_objective": ratio(signed_delta),
        "q24_objective": ratio(objective_z + signed_delta),
        "parent_objective": ratio(objective_p),
        "q24_gap_upper_bound": ratio(gap_q), "q24_uniform_gap_upper_bound": ratio(uniform),
        "q24_gap_gate_max": ratio(MAX_GAP), "q24_gap_gate_passed": gap_q <= MAX_GAP,
        "T1_source_conditional_integer_ridge_grid_gap_upper_bound": ratio(gap_q + F(7, 2 * Q)),
        "new_objective_is_not_the_prior_isotropic_objective": True,
        "integer_grid_exact_optimality_claimed": False, "V1_utility_established": False,
        "new_solver_calls_in_bounds": 0,
    }


def actual_augmented_diagnostics(top, response, scales, ridge_response, raw, returned_fun):
    """Separate exact binary64 matrix residual, including rounded bottom response."""
    x = [F.from_float(v) for v in raw]
    a = [[F.from_float(v) for v in row] for row in top]
    b, s, t = map(lambda values: [F.from_float(v) for v in values],
                  (response, scales, ridge_response))
    residual = [dot(row, x) - target for row, target in zip(a, b, strict=True)]
    bottom = [sj * xj - tj for sj, xj, tj in zip(s, x, t, strict=True)]
    gradient = [sum((row[j] * r for row, r in zip(a, residual, strict=True)), F())
                + s[j] * bottom[j] for j in range(WIDTH)]
    require(type(returned_fun) is list and len(returned_fun) == 281
            and all(type(v) is float and math.isfinite(v) for v in returned_fun),
            "complete raw finite augmented residual")
    errors = [abs(F.from_float(got) - expected)
              for got, expected in zip(returned_fun, residual + bottom, strict=True)]
    return {
        "binary64_augmented_objective": ratio((dot(residual, residual) + dot(bottom, bottom)) / 2),
        "binary64_augmented_gradient_linf_at_raw": ratio(max(map(abs, gradient))),
        "max_raw_fun_consistency_error": ratio(max(errors)),
        "raw_fun_consistency_within_1e_minus_12": max(errors) <= F(1, 10 ** 12),
        "bottom_uses_literal_s_squared_x_minus_s_t": True,
        "assumed_exact_ridge_equals_rounded_augmented_ridge": False,
        "these_diagnostics_do_not_replace_exact_intended_objective_gate": True,
    }

