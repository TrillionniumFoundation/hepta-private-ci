"""Exact image-support bounds for one frozen fullfit zero direction.
Execution status belongs to separately pinned qualification and run receipts.
"""
from fractions import Fraction as Q

BETA = Q.from_float(0.1)
A_H = Q.from_float(1.02)  # Actual common_value literal; not 1+F64(.02).
LAMBDA = Q.from_float(0.005)
SUPPORTS = {
    "original_common_value_guard": (Q(-4), Q(0)),
    "bounded_sigmoid_MSE_mathematical_contract": (Q(-5, 4), Q(-1, 4)),
}


class ContractError(ValueError):
    pass


def encoded(value):
    if isinstance(value, Q):
        return {"numerator": str(value.numerator),
                "denominator": str(value.denominator)}
    if isinstance(value, dict):
        return {key: encoded(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [encoded(item) for item in value]
    return value


def add_count(work, name, amount=1):
    work[name] = work.get(name, 0) + amount


def quadratic_range(coefficients, lo, hi, work):
    if lo > hi:
        raise ContractError("empty quadratic domain")
    a, b, c = coefficients
    points = [lo] if lo == hi else [lo, hi]
    if a:
        vertex = -b / (2 * a)
        if lo < vertex < hi:
            points.append(vertex)
    values = []
    for point in points:
        add_count(work, "quadratic_points_attempted")
        value = (a * point + b) * point + c
        values.append((value, point))
        add_count(work, "quadratic_points_completed")
    minimum, maximum = min(values), max(values)
    return minimum[0], maximum[0], minimum[1], maximum[1]


def divide_interval(numerator, denominator, work):
    lo, hi = denominator
    if lo <= 0 or lo > hi or numerator[0] > numerator[1]:
        raise ContractError("positive denominator interval required")
    values = []
    for x in numerator:
        for y in denominator:
            add_count(work, "interval_quotients_attempted")
            values.append(x / y)
            add_count(work, "interval_quotients_completed")
    return min(values), max(values)


def multiply_interval(value, interval):
    products = [value * endpoint for endpoint in interval]
    return min(products), max(products)


def sign_of(interval):
    lo, hi = interval
    if lo > 0:
        return "STRICTLY_POSITIVE_FOR_ALL_IMAGE_ATOMS_IN_THIS_SUPPORT"
    if hi < 0:
        return "STRICTLY_NEGATIVE_FOR_ALL_IMAGE_ATOMS_IN_THIS_SUPPORT"
    if lo == hi == 0:
        return "EXACT_ZERO_FOR_ALL_IMAGE_ATOMS_IN_THIS_SUPPORT"
    if hi == 0:
        return "NONPOSITIVE_ZERO_IS_GLOBAL_MAX_ON_DECLARED_RAY_NOT_UNIQUE"
    return "UNDETERMINED_NO_ADOPTION_OR_STEP"

def same_sign_refinement(A, B, mean_s, variance_min_poly,
                         support, sqrt_upper, work):
    """The A=0 branch never divides by A. No sqrt or inverse is called."""
    if not A:
        return None, {"status": "A_ZERO_EXACT_DIRECT_BRANCH"}
    if not BETA:
        return (A, A), {"status": "BETA_ZERO_EXACT_DIRECT_BRANCH"}
    lo, hi = support
    intercept = B / A - mean_s / 2
    rmax, rmin = intercept - lo / 2, intercept - hi / 2
    top = 1 + BETA * max(Q(0), -rmin)  # sqrt >= 1.
    if rmax <= 0:
        return multiply_interval(A, (Q(1), top)), {
            "status": "C_OVER_A_NONPOSITIVE_ON_ALL_SUPPORT",
            "ratio_range": (rmin, rmax)}
    # R(r)=intercept-r/2>0. Including an R=0 endpoint is safe.
    right = min(hi, 2 * intercept)
    if right < lo:
        raise ContractError("positive-ratio interval inconsistency")
    va, vb, vc = variance_min_poly
    poly = (va - BETA * BETA / 4,
            vb + BETA * BETA * intercept,
            1 + vc - BETA * BETA * intercept * intercept)
    pmin, _, argmin, _ = quadratic_range(poly, lo, right, work)
    proof = {"status": "POLYNOMIAL_NOT_STRICTLY_POSITIVE",
             "ratio_range": (rmin, rmax), "positive_ratio_domain": (lo, right),
             "polynomial": poly, "minimum": pmin, "argmin": argmin,
             "argmin_is_outer_support_only": True}
    if pmin <= 0:
        return None, proof
    margin = min(Q(1), pmin / (
        sqrt_upper * (sqrt_upper + BETA * rmax)))
    if margin <= 0:
        raise ContractError("positive polynomial margin lost")
    proof.update(status="STRICT_SAME_SIGN_AS_A",
                 positive_bracket_lower=margin)
    return multiply_interval(A, (margin, top)), proof


def bound_direction(speech_y, speech_dy, support_key, work):
    if (len(speech_y) != 64 or len(speech_dy) != 64
            or any(type(x) is not Q for x in (*speech_y, *speech_dy))
            or any(not Q(-3, 4) <= y <= Q(-1, 4) for y in speech_y)):
        raise ContractError("exact sixty-four zero-head speech atoms")
    if support_key not in SUPPORTS:
        raise ContractError("unfrozen image support")
    add_count(work, "support_reports_attempted")
    mean_s = sum(speech_y, Q(0)) / 64
    variance_s = sum(((y - mean_s) ** 2 for y in speech_y), Q(0)) / 64
    A = sum(speech_dy, Q(0)) / 128
    B = sum((y * d for y, d in zip(speech_y, speech_dy)), Q(0)) / 128
    if variance_s < 0:
        raise ContractError("negative exact speech variance")
    lo, hi = SUPPORTS[support_key]
    vmin_poly = (Q(1, 4), -mean_s / 2,
                 variance_s / 2 + mean_s * mean_s / 4)
    vmax_poly = (Q(-1, 4), (lo + hi - mean_s) / 2,
                 variance_s / 2 + mean_s * mean_s / 4 - lo * hi / 2)
    vmin, _, _, _ = quadratic_range(vmin_poly, lo, hi, work)
    _, vmax, _, _ = quadratic_range(vmax_poly, lo, hi, work)
    if not 0 <= vmin <= vmax:
        raise ContractError("invalid exact variance enclosure")
    # Rational sqrt enclosure, without sqrt/isqrt or a libm assumption.
    sqrt_lo = 1 + vmin / (2 + vmin)
    sqrt_hi = 1 + vmax / 2
    mean_interval = ((mean_s + lo) / 2, (mean_s + hi) / 2)
    cvalues = [B - A * mu for mu in mean_interval]
    c_interval = (min(cvalues), max(cvalues))
    ratio = divide_interval(c_interval, (sqrt_lo, sqrt_hi), work)
    coarse = (A - BETA * ratio[1], A - BETA * ratio[0])
    refinement, proof = same_sign_refinement(
        A, B, mean_s, vmin_poly, (lo, hi), sqrt_hi, work)
    enclosure = coarse
    if refinement is not None:
        enclosure = (max(coarse[0], refinement[0]),
                     min(coarse[1], refinement[1]))
        if enclosure[0] > enclosure[1]:
            raise ContractError("inconsistent exact enclosures")
    u_direction = divide_interval(
        enclosure, (A_H - LAMBDA, A_H + LAMBDA), work)
    add_count(work, "support_reports_completed")
    return {
        "scope": "one fixed fullfit head; train zero-point derivative only",
        "support_key": support_key, "image_support": (lo, hi),
        "image_atoms_observed": False, "original_image_moments_reconstructed": False,
        "image_mass": Q(1, 2), "image_conditional_mean_support": (lo, hi),
        "image_variance_constraint": "0 <= v_image <= (b-r)*(r-a)",
        "uniform_atoms": 128, "beta_word_exact": BETA,
        "a_H_word_exact": A_H, "lambda_word_exact": LAMBDA,
        "speech_mean": mean_s, "speech_variance": variance_s,
        "A": A, "B": B, "mu_interval": mean_interval,
        "variance_interval": (vmin, vmax),
        "sqrt_interval_rational": (sqrt_lo, sqrt_hi),
        "coarse_F_direction": coarse, "polynomial_refinement": proof,
        "F_direction_interval": enclosure, "U_direction_interval": u_direction,
        "decision": sign_of(enclosure),
        "zero_is_global_max_on_declared_ray": enclosure[1] <= 0,
        "unique_maximum_claimed": False,
        "ndu_roots": 0, "sqrt_or_isqrt_calls": 0,
        "tanh_or_exp_calls": 0, "optimizer_calls": 0,
        "finite_step_selected": False, "validation_guaranteed": False,
        "OOF_derivative_computed": False}


def bounded_step_certificate(direction, ray, work):
    """Real-function certificate only; no parameter write or model replay."""
    add_count(work, "step_certificates_attempted")
    Qz = ray["speech_weighted_logit_square_mean"]
    cap = ray["alpha_cap_exact"]
    if type(Qz) is not Q or Qz < 0 or not 0 < cap <= 1:
        raise ContractError("exact ray curvature inputs")
    curvature = (Q(4, 3) * (1 + 4 * BETA) + 4 * BETA) * Qz
    g0, ghi = direction["F_direction_interval"]
    A = direction["A"]
    result = {
        "L_exact": curvature, "g0_robust_lower": g0, "A_exact": A,
        "M_fixed": Q(4), "actual_weight_edit_allowed": False,
        "folded_weight_roundoff_certified": False,
        "validation_or_OOF_improvement_claimed": False,
        "applies_only_if_this_support_contract_is_valid": True}
    if curvature == 0:
        if g0 != 0 or ghi != 0 or A != 0:
            raise ContractError("zero effective logits must give exact zero direction")
        result["status"] = "ZERO_LOGITS_NO_TRAINING_CHANGE"
    elif g0 <= 0:
        result["status"] = "NO_STRICT_POSITIVE_DIRECTION_LOWER_BOUND"
    elif A <= 0:
        result["status"] = "NO_SIMULTANEOUS_TRAIN_MSE_GAIN_CERTIFICATE"
    else:
        mse_cap = 3 * A / (4 * Qz)
        ceiling = min(cap, g0 / curvature, mse_cap)
        result["mean_MSE_step_cap"] = mse_cap
        n, d = ceiling.numerator, ceiling.denominator
        exponent = max(0, d.bit_length() - n.bit_length())
        if n * (1 << exponent) < d:
            exponent += 1
        result.update(alpha_ceiling_exact=ceiling,
                      proposed_dyadic_exponent=exponent)
        if exponent > 1074:
            result["status"] = "NO_POSITIVE_BINARY64_STEP_BELOW_CERTIFIED_CEILING"
        else:
            alpha = Q(1, 1 << exponent)
            if not 0 < alpha <= ceiling or alpha <= ceiling / 2:
                raise ContractError("dyadic floor-step inconsistency")
            delta_F = alpha * g0 / 2
            result.update(
                status="REAL_FUNCTION_TRAIN_GAIN_CERTIFICATE_ONLY",
                alpha_exact=alpha, delta_F_lower=delta_F,
                mean_train_MSE_decrease_lower=2 * A * alpha,
                delta_U_lower=delta_F / (A_H + LAMBDA),
                binary64_alpha_representable=True)
    add_count(work, "step_certificates_completed")
    return result
