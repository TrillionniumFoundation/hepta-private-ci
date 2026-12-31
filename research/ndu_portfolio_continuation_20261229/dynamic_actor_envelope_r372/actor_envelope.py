"""Exact conditional bounds; no decoder, training, or NDU root execution."""
from fractions import Fraction as Q
from math import isqrt


def need(ok, message):
    if not ok:
        raise ValueError(message)


def rational(value):
    need(type(value) in (int, str, Q), "exact rational required")
    return Q(value)


def nonnegative(value, name):
    value = rational(value)
    need(value >= 0, name + " must be nonnegative")
    return value


def sqrt_enclosure(value, bits=96):
    value = nonnegative(value, "square-root argument")
    need(type(bits) is int and 1 <= bits <= 512, "fixed sqrt precision")
    scale = 1 << bits
    integer = isqrt(value.numerator * scale * scale // value.denominator)
    low = Q(integer, scale)
    high = low if low * low == value else Q(integer + 1, scale)
    need(low * low <= value <= high * high, "outward sqrt enclosure")
    return low, high


def law_envelope(beta, delta, width, score, relative_second,
                 payoff_first, payoff_second=0, bits=96):
    beta = nonnegative(beta, "fixed beta")
    delta = rational(delta)
    need(delta > 0, "fixed delta must be positive")
    width = nonnegative(width, "payoff width")
    score = nonnegative(score, "relative first derivative")
    relative_second = nonnegative(relative_second, "p_second / p bound")
    first = nonnegative(payoff_first, "payoff first derivative")
    second = nonnegative(payoff_second, "payoff second derivative")
    sigma, variance = width / 2, width * width / 4
    if beta == 0:
        law_first = score * sigma
        extra_second = 2 * first * score + relative_second * sigma
        return {
            "profile": "fixed_beta_zero_mean", "kappa_lower": None,
            "w_l2_upper": Q(0), "density_l2_upper": Q(1),
            "law_divergence_first_upper": Q(0),
            "q_derivative_weighted_l2_upper": score,
            "q_derivative_l1_upper": score, "law_first_upper": law_first,
            "risk_first_upper": first + law_first,
            "risk_second_extra_upper": extra_second,
            "risk_second_upper": second + extra_second,
        }
    radical_high = sqrt_enclosure(1 + variance / delta, bits)[1]
    k = beta / radical_high
    r = beta * sqrt_enclosure(delta * variance / (delta + variance), bits)[1]
    h = sqrt_enclosure(1 + r * r, bits)[1]
    need(0 < k <= beta and r >= 0 and h >= 1, "valid outward constants")
    a = sigma + beta * variance / 2
    p = score * (2 * r + r * r)
    q = beta * first + score * h + r * p / (2 * delta * k * k)
    extra_second = (
        first * q + (score * h * q + score * score * h * h) / k
        + p * (2 * r * q + p) / (4 * delta * k * k * k)
        + relative_second * a
    )
    return {
        "profile": "fixed_positive_beta_simplex",
        "kappa_lower": k, "w_l2_upper": r, "density_l2_upper": h,
        "law_divergence_first_upper": p,
        "q_derivative_weighted_l2_upper": q, "q_derivative_l1_upper": q,
        "law_first_upper": score * a, "risk_first_upper": first + score * a,
        "risk_second_extra_upper": extra_second,
        "risk_second_upper": second + extra_second,
    }


def continue_envelope(child_first, child_second, beta, delta, width, score,
                      relative_second, reward_first, reward_second,
                      cost_first, cost_second, gamma, inverse_first,
                      inverse_second, bits=96):
    child_first = tuple(nonnegative(x, "child first") for x in child_first)
    child_second = tuple(nonnegative(x, "child second") for x in child_second)
    need(len(child_first) == len(child_second) > 0, "aligned nonempty child bounds")
    reward_first = nonnegative(reward_first, "reward first")
    reward_second = nonnegative(reward_second, "reward second")
    cost_first = nonnegative(cost_first, "cost first")
    cost_second = nonnegative(cost_second, "cost second")
    gamma = nonnegative(gamma, "fixed gamma")
    alpha = nonnegative(inverse_first, "outer inverse first")
    eta = nonnegative(inverse_second, "outer inverse second")
    first = reward_first + gamma * max(child_first)
    second = reward_second + gamma * max(child_second)
    risk = law_envelope(beta, delta, width, score, relative_second,
                        first, second, bits)
    b_first = risk["risk_first_upper"] + cost_first
    b_second = risk["risk_second_upper"] + cost_second
    return {
        "kind": "CONTINUE_CONDITIONAL",
        "payoff_first_upper": first, "payoff_second_upper": second,
        "outer_input_first_upper": b_first, "outer_input_second_upper": b_second,
        "value_first_upper": alpha * b_first,
        "value_second_upper": alpha * b_second + eta * b_first * b_first,
        "risk": risk,
    }


def stop_envelope(first, second):
    return {
        "kind": "STOP_CONDITIONAL",
        "value_first_upper": nonnegative(first, "terminal first"),
        "value_second_upper": nonnegative(second, "terminal second"),
    }


def critic_credit_envelope(beta, delta, true_width, score, value_error,
                           derivative_error, approximate_first,
                           primitive_gradient_error=0, bits=96):
    value_error = nonnegative(value_error, "true value error")
    derivative_error = nonnegative(derivative_error, "true credit error")
    approximate_first = nonnegative(approximate_first, "approximate payoff derivative")
    primitive_gradient_error = nonnegative(primitive_gradient_error, "primitive error")
    beta = nonnegative(beta, "fixed beta")
    width = nonnegative(true_width, "true payoff width") + 2 * value_error
    risk = law_envelope(beta, delta, width, score, 0, 0, 0, bits)
    law_lipschitz = risk["q_derivative_weighted_l2_upper"]
    return {
        "interpolation_width": width, "law_credit_y_lipschitz_upper": law_lipschitz,
        "credit_error_upper": derivative_error
        + (beta * approximate_first + law_lipschitz) * value_error
        + primitive_gradient_error,
        "scope": "basepoint critic error; no whole-path critic claim",
    }


def partitioned_s23(gradient, coordinate_error, actual_delta, slabs,
                    endpoint_error_old=0, endpoint_error_new=0):
    gradient = tuple(map(rational, gradient))
    errors = tuple(nonnegative(x, "coordinate error") for x in coordinate_error)
    delta = tuple(map(rational, actual_delta))
    need(len(gradient) == len(errors) == len(delta) > 0, "aligned actual parameter step")
    old_error = nonnegative(endpoint_error_old, "old endpoint error")
    new_error = nonnegative(endpoint_error_new, "new endpoint error")
    dot = sum((g * d for g, d in zip(gradient, delta)), Q(0))
    uncertainty = sum((e * abs(d) for e, d in zip(errors, delta)), Q(0))
    cursor, curvature, weight_sum = Q(0), Q(0), Q(0)
    recorded = []
    for raw in slabs:
        need(len(raw) == 3, "slab needs left, right, signed lower curvature")
        left, right, lower = map(rational, raw)
        need(left == cursor and left < right <= 1, "contiguous ordered actual-curve slabs")
        weight = (right - left) * (1 - (left + right) / 2)
        need(weight >= 0, "nonnegative integral weight")
        curvature += weight * lower
        weight_sum += weight
        recorded.append({"left": left, "right": right, "weight": weight, "lower": lower})
        cursor = right
    need(cursor == 1 and weight_sum == Q(1, 2), "complete actual curve coverage")
    real_lower = dot - uncertainty + curvature
    machine_lower = real_lower - old_error - new_error
    return {
        "gradient_dot_actual_delta": dot, "coordinate_uncertainty": uncertainty,
        "integrated_signed_curvature_lower": curvature, "weight_sum": weight_sum,
        "real_gain_lower": real_lower, "machine_gain_lower": machine_lower,
        "positive_under_declared_premises": machine_lower > 0,
        "slabs": recorded, "premises_verified_by_this_module": False,
    }
