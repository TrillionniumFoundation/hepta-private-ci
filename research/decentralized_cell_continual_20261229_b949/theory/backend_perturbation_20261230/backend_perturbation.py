"""Conditional rational bounds, not a model, fit, or admission gate.

Caller-supplied norm and residual bounds require external evidence.
No hash gate, empirical statistic, probability law, or permission is replaced.
"""
from dataclasses import dataclass
from fractions import Fraction
from math import isqrt

U64 = Fraction(1, 1 << 53)
HALF_SUBNORMAL64 = Fraction(1, 1 << 1075)


def rational(value, *, positive=False):
    if type(value) not in (int, Fraction):
        raise TypeError("exact int or Fraction required")
    value = Fraction(value)
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > 16384:
        raise ValueError("input bit bound exceeded")
    if value < 0 or (positive and value == 0):
        raise ValueError("invalid bound sign")
    return value


def signed(value):
    if type(value) not in (int, Fraction):
        raise TypeError("exact coordinate required")
    rational(abs(value))
    return Fraction(value)


def dimension(value, maximum=4096):
    if type(value) is not int or not 1 <= value <= maximum:
        raise ValueError("dimension outside bounded domain")
    return value


def sqrt_upper(value, *, bits=64):
    """Smallest nonnegative 2**(-bits) grid point enclosing sqrt(value)."""
    value = rational(value)
    if type(bits) is not int or not 8 <= bits <= 128:
        raise ValueError("invalid square-root precision")
    scaled = value.numerator << (2 * bits)
    k = isqrt(scaled // value.denominator)
    if k * k * value.denominator < scaled:
        k += 1
    return Fraction(k, 1 << bits)


def norm_upper(values, *, bits=64):
    values = tuple(signed(v) for v in values)
    dimension(len(values))
    return sqrt_upper(sum((v * v for v in values), Fraction()), bits=bits)


@dataclass(frozen=True)
class LiftBound:
    z_l2: Fraction
    normalized_quadratic_l2: Fraction
    feature_l2: Fraction


def shared_lift_bound(hidden_delta, scale_h_lower, scale_q_lower, z_a, z_b):
    """Exact shared two-layer normalizers; upper-triangle multiplier is one."""
    e, ra, rb = map(rational, (hidden_delta, z_a, z_b))
    sh = rational(scale_h_lower, positive=True)
    sq = rational(scale_q_lower, positive=True)
    dz = e / sh
    dq = (ra + rb) * dz / sq
    return LiftBound(dz, dq, sqrt_upper(dz * dz + dq * dq))


def normalization_roundoff(centered_l2, scale_lower, width):
    """Separate binary64 RN subtract/divide, no overflow, gradual underflow."""
    c = rational(centered_l2)
    s = rational(scale_lower, positive=True)
    root_d = sqrt_upper(dimension(width))
    return ((2 * U64 + U64 * U64) * c / s
            + root_d * HALF_SUBNORMAL64 * ((1 + U64) / s + 1))


def quadratic_roundoff(stored_z_l2, q_mean_l2, scale_q_lower, width):
    r, m = rational(stored_z_l2), rational(q_mean_l2)
    s = rational(scale_q_lower, positive=True)
    d = dimension(width)
    pairs = dimension(d * (d + 1) // 2)
    product = U64 * r * r + sqrt_upper(pairs) * HALF_SUBNORMAL64
    return product / s + normalization_roundoff(r * r + m + product, s, pairs)


def shared_lift_fp64_bound(hidden_delta, scale_h_lower, scale_q_lower,
                           centered_h_a, centered_h_b, q_mean,
                           stored_z_a, stored_z_b, *, width=32):
    """Only elementwise errors; no BLAS, covariance or spectrum certificate."""
    e = rational(hidden_delta)
    sh = rational(scale_h_lower, positive=True)
    sq = rational(scale_q_lower, positive=True)
    ra, rb = rational(stored_z_a), rational(stored_z_b)
    dz = (e / sh + normalization_roundoff(centered_h_a, sh, width)
          + normalization_roundoff(centered_h_b, sh, width))
    dq = ((ra + rb) * dz / sq
          + quadratic_roundoff(ra, q_mean, sq, width)
          + quadratic_roundoff(rb, q_mean, sq, width))
    return LiftBound(dz, dq, sqrt_upper(dz * dz + dq * dq))


def reestimated_lift_bound(hidden_delta, scale_h_b_lower, scale_q_b_lower,
                           mean_h_delta, inverse_scale_h_delta, centered_h_a,
                           z_a, z_b, mean_q_delta, inverse_scale_q_delta,
                           centered_q_a):
    """Exact different normalizers; every mean/reciprocal-scale gap is explicit."""
    e, dm, ds, ha, ra, rb, dn, dt, qa = map(rational, (
        hidden_delta, mean_h_delta, inverse_scale_h_delta, centered_h_a,
        z_a, z_b, mean_q_delta, inverse_scale_q_delta, centered_q_a))
    sh = rational(scale_h_b_lower, positive=True)
    sq = rational(scale_q_b_lower, positive=True)
    dz = (e + dm) / sh + ds * ha
    dq = ((ra + rb) * dz + dn) / sq + dt * qa
    return LiftBound(dz, dq, sqrt_upper(dz * dz + dq * dq))


def true_normal_residual_bound(stored_residual, matrix_error, weight_norm, rhs_error):
    """Ahat=A+Gamma, Bhat=B+Xi implies g=d-Gamma W+Xi."""
    d, g, w, x = map(rational, (stored_residual, matrix_error, weight_norm, rhs_error))
    return d + g * w + x


def symmetric_gershgorin_lower(matrix):
    """Nonpositive is inconclusive; there is no nominal-lambda fallback."""
    a = tuple(tuple(signed(v) for v in row) for row in matrix)
    n = dimension(len(a), 560)
    if any(len(row) != n for row in a):
        raise ValueError("square matrix required")
    if any(a[i][j] != a[j][i] for i in range(n) for j in range(i)):
        raise ValueError("exact symmetry required")
    return min(a[i][i] - sum((abs(a[i][j]) for j in range(n) if j != i),
                             Fraction()) for i in range(n))


def stored_system_displacement_bound(alpha_b, matrix_delta, rhs_delta,
                                      weight_a, residual_a, residual_b):
    """Two actual stored systems; no design-matrix interpretation implied."""
    alpha = rational(alpha_b, positive=True)
    da, db, wa, ra, rb = map(rational, (matrix_delta, rhs_delta, weight_a,
                                        residual_a, residual_b))
    return (db + da * wa + ra + rb) / alpha


def ridge_displacement_bound(rows, design_delta, design_b, data_residual_a,
                             weight_a, alpha_b, normal_residual_a, normal_residual_b):
    """Same targets, fixed bias, lambda and prior; true normal-equation residuals.

    The exact matrix X.T X/n+lambda I has lower bound lambda. This does not
    certify a different floating covariance matrix, nor its computed residual.
    """
    dimension(rows, 51200)
    e, xb, r, w, ga, gb = map(rational, (design_delta, design_b, data_residual_a,
                                         weight_a, normal_residual_a, normal_residual_b))
    alpha = rational(alpha_b, positive=True)
    return (e * (r + xb * w) / rows + ga + gb) / alpha


def same_objective_change_bound(rows, design_a, regularizer, weight_delta, residual_a):
    """Upper bound for mean SSE+lambda||W-P||^2, with no 1/2 convention."""
    dimension(rows, 51200)
    xa, dw, ga = map(rational, (design_a, weight_delta, residual_a))
    lam = rational(regularizer, positive=True)
    return 2 * ga * dw + (xa * xa / rows + lam) * dw * dw


def prediction_bound(query_b, weight_delta, query_delta, weight_a,
                      bias_delta, score_roundoff_a, score_roundoff_b):
    xb, dw, e, wa, db, ea, eb = map(rational, (
        query_b, weight_delta, query_delta, weight_a, bias_delta,
        score_roundoff_a, score_roundoff_b))
    return xb * dw + e * wa + db + ea + eb


def log_upper_at_least_one(value):
    """Exact rational ln upper bound: min(x-1, .7 ceil(log2 x))."""
    v = rational(value, positive=True)
    if v < 1:
        raise ValueError("log argument must be at least one")
    if v == 1:
        return Fraction()
    q = max(0, v.numerator.bit_length() - v.denominator.bit_length())
    if Fraction(1 << q) < v:
        q += 1
    return min(v - 1, Fraction(7 * q, 10))


@dataclass(frozen=True)
class MetricBounds:
    probability_delta_l2: Fraction
    brier_absolute_difference: Fraction
    minimum_probability_lower: Fraction
    nll_absolute_difference: Fraction | None
    tv_if_both_are_distributions: Fraction
    utility_if_both_are_distributions: Fraction


def simplex_metric_bounds(score_delta, classes, uniform_mix, utility_range,
                            probability_error_a, probability_error_b):
    """Brier/NLL include final-vector residuals; TV/utility require distributions.

    The latter must share actions, context and utility. Neither normalization,
    true residual bounds, statistical coverage nor population transfer is attested.
    """
    c = dimension(classes)
    if c < 2:
        raise ValueError("at least two classes required")
    eta = rational(uniform_mix, positive=True)
    if eta >= 1:
        raise ValueError("mix must be smaller than one")
    e, ur, ea, eb = map(rational, (score_delta, utility_range,
                                  probability_error_a, probability_error_b))
    dp = (1 - eta) * e + ea + eb
    brier = dp * (2 * sqrt_upper(2) + ea + eb)
    lower = eta / c - max(ea, eb)
    nll = log_upper_at_least_one(1 + dp / lower) if lower > 0 else None
    tv = min(Fraction(1), sqrt_upper(c) * dp / 2)
    return MetricBounds(dp, brier, lower, nll, tv, ur * tv)


def argmax_stable(parent_margin, compared_vector_delta_linf):
    """Strict margin on the actual vectors defining argmax."""
    return rational(parent_margin) > 2 * rational(compared_vector_delta_linf)


@dataclass(frozen=True)
class ProjectionCertificate:
    normalized: tuple
    variational_gap: Fraction
    normalized_projection_error_l2: Fraction
    raw_normalization_error_l2: Fraction
    raw_projection_error_l2: Fraction


def projection_gap_certificate(scores, approximate):
    """Exact gap using every actual score/output coordinate; mass alone is insufficient."""
    s = tuple(signed(v) for v in scores)
    p = tuple(rational(v) for v in approximate)
    dimension(len(s))
    if len(s) < 2 or len(s) != len(p):
        raise ValueError("aligned projection vectors required")
    mass = sum(p, Fraction())
    if mass == 0:
        raise ValueError("positive approximate mass required")
    v = tuple(x / mass for x in p)
    grad = tuple(x - y for x, y in zip(v, s))
    gap = sum((g * x for g, x in zip(grad, v)), Fraction()) - min(grad)
    if gap < 0:
        raise ArithmeticError("exact simplex gap cannot be negative")
    ep = sqrt_upper(gap)
    en = norm_upper((x - y for x, y in zip(p, v)))
    return ProjectionCertificate(v, gap, ep, en, ep + en)


def final_probability_error_bound(scores, projected, final, uniform_mix):
    """Actual final vector vs ideal mixed projection at the same exact scores.

    Exact normalization of the observed intermediate is only a comparison vector.
    Its gap and the observed final residual enclose normalization/mixing errors.
    Unretained intermediate/output vectors cannot be invented.
    """
    cert = projection_gap_certificate(scores, projected)
    eta = rational(uniform_mix, positive=True)
    if eta >= 1:
        raise ValueError("mix must be smaller than one")
    p = tuple(signed(v) for v in final)
    if len(p) != len(cert.normalized):
        raise ValueError("aligned final probabilities required")
    mixed = tuple((1 - eta) * v + eta / len(p) for v in cert.normalized)
    residual = norm_upper((x - y for x, y in zip(p, mixed)))
    return (1 - eta) * cert.normalized_projection_error_l2 + residual
