"""Strict two-atom real C0 forward, no floating transcendental/root evaluation.

The exp callable must be the pinned c5bdcc79 implementation. A caller retains
every exp request/return. This module emits each domain/score/bisection return
before its checks. Only the fixed real problem is certified, not IEEE execution.
"""
from fractions import Fraction as F

BISECTIONS = 192
MAX_RATIONAL_BITS = 32768
ROOT_WIDTH = F(1, 1 << 160)


def need(condition, message):
    if not condition:
        raise ValueError(message)


def rational(x):
    if type(x) is not F:
        raise TypeError("strict C0 operands must be Fraction")
    need(max(abs(x.numerator).bit_length(), x.denominator.bit_length()) <= MAX_RATIONAL_BITS,
         "fixed rational bit budget")
    return x


def pair(value, name):
    need(type(value) is tuple and len(value) == 2, name + " must be a two-tuple")
    return tuple(rational(x) for x in value)


def square_interval(interval):
    lo, hi = pair(interval, "interval")
    need(lo <= hi, "ordered interval")
    if lo <= 0 <= hi:
        return F(), max(lo * lo, hi * hi)
    return min(lo * lo, hi * hi), max(lo * lo, hi * hi)


def bisect_target(target, lower, upper, rho, kappa, *, emit, label):
    for v in (target, lower, upper, rho, kappa):
        rational(v)
    request = {"target": target, "initial_lower": lower, "initial_upper": upper,
               "rho": rho, "kappa": kappa, "fixed_steps": BISECTIONS}
    emit(label + ".request", request)
    calls = 0

    def polynomial(y):
        nonlocal calls
        calls += 1
        return rational((1 + rho) * y + kappa * y * y * y)

    f_lower, f_upper = polynomial(lower), polynomial(upper)
    initial = {"F_lower": f_lower, "target": target, "F_upper": f_upper}
    emit(label + ".initial_return", initial)
    need(lower <= upper and rho >= 0 and kappa >= 0
         and f_lower <= target <= f_upper, "valid monotone inverse bracket")
    original_width = upper - lower
    for _ in range(BISECTIONS):
        middle = (lower + upper) / 2
        fm = polynomial(middle)
        if fm < target:
            lower = middle
        elif fm > target:
            upper = middle
        else:
            lower = upper = middle
    f_lower, f_upper = polynomial(lower), polynomial(upper)
    result = {"target": target, "interval": (lower, upper),
              "F_lower": f_lower, "F_upper": f_upper,
              "final_F_inequalities": (f_lower <= target, target <= f_upper),
              "width": upper - lower, "proved_width_limit": original_width / (1 << BISECTIONS),
              "bisection_steps": BISECTIONS, "polynomial_evaluations": calls,
              "all_iteration_values_retained": False,
              "final_exact_bracket_is_the_certificate": True}
    emit(label + ".return", result)
    need(all(result["final_F_inequalities"]) and result["width"] <= result["proved_width_limit"],
         "exact final inverse certificate")
    need(calls == BISECTIONS + 4, "fixed polynomial count")
    return result


def forward(request, *, exp, emit):
    need(type(request) is dict and set(request) == {"weights", "increments", "children", "coefficients", "box"},
         "complete strict C0 input")
    wm, wp = pair(request["weights"], "raw weights")
    xm, xp = pair(request["increments"], "increments")
    vm, vp = pair(request["children"], "children")
    lower, upper = pair(request["box"], "common box")
    coefficients = request["coefficients"]
    need(type(coefficients) is tuple and len(coefficients) == 3, "three coefficients")
    rho, kappa, amplitude = tuple(rational(x) for x in coefficients)
    need(wm > 0 and wp > 0 and xm < xp and lower <= 0 <= upper and lower < upper,
         "positive raw law, nondegenerate increments and a common box containing zero")
    need(rho >= 0 and kappa >= 0 and amplitude >= 0,
         "nonnegative damping, cubic and risk coefficients")
    need(lower <= min(vm, vp) and max(vm, vp) <= upper, "children in fixed comparison box")
    total = rational(wm + wp)
    q, p = rational(wm / total), rational(wp / total)
    d = rational(xp - xm)
    width = upper - lower
    margin = rational(min(p, q) * d * d - 2 * amplitude * width)
    mean = rational(q * vm + p * vp)
    z = rational((vp - vm) / d)
    domain = {"raw_weight_total": total, "normalized_weights": (q, p),
              "increment_difference": d, "box": (lower, upper), "width": width,
              "positive_score_margin": margin, "mean": mean, "Z": z,
              "exp_argument": 2 * z, "coefficients": coefficients,
              "inverse_sup_norm_sensitivity": 1 / (1 + rho)}
    emit("domain.return", domain)
    need(margin > 0, "strict whole-box score positivity gate")
    need(abs(2 * z) <= 64, "unchanged strict exp argument domain")
    exponential = exp(2 * z)  # The injected wrapper retains this full API return immediately.
    elo, ehi = rational(exponential.lo), rational(exponential.hi)
    need(0 < elo <= ehi, "positive exact exp enclosure")
    tanh = (rational((elo - 1) / (elo + 1)), rational((ehi - 1) / (ehi + 1)))
    risk = square_interval(tanh)
    raw_score = (rational(mean - amplitude * risk[1]), rational(mean - amplitude * risk[0]))
    child_range = (min(vm, vp), max(vm, vp))
    score = (max(raw_score[0], child_range[0]), min(raw_score[1], child_range[1]))
    score_return = {"exp_interval": (elo, ehi), "tanh_interval": tanh,
                    "tanh_squared_interval": risk, "unintersected_score": raw_score,
                    "proved_score_range_by_whole_box_monotonicity": child_range,
                    "score_interval": score, "intersection_uses_a_proved_range": True}
    emit("score.return", score_return)
    need(tanh[0] <= tanh[1] and risk[0] >= 0 and score[0] <= score[1],
         "ordered score intersection")
    bracket = (min(F(), vm, vp), max(F(), vm, vp))
    lo_inverse = bisect_target(score[0], *bracket, rho, kappa, emit=emit, label="lower_inverse")
    hi_inverse = bisect_target(score[1], *bracket, rho, kappa, emit=emit, label="upper_inverse")
    root = (lo_inverse["interval"][0], hi_inverse["interval"][1])
    width_bound = 2 * (bracket[1] - bracket[0]) / (1 << BISECTIONS) + (score[1] - score[0]) / (1 + rho)
    result = {"schema": "ndu.strict-two-atom-C0.forward.v1", "input": request,
              "domain": domain, "score": score_return,
              "lower_target_inverse": lo_inverse, "upper_target_inverse": hi_inverse,
              "root_interval": root, "root_width": root[1] - root[0],
              "proved_root_width_bound": width_bound, "fixed_width_limit": ROOT_WIDTH,
              "final_full_score_F_inequalities": (
                  lo_inverse["F_lower"] <= score[0], score[1] <= hi_inverse["F_upper"]),
              "exp_calls": 1, "bisection_steps": 2 * BISECTIONS,
              "polynomial_evaluations": lo_inverse["polynomial_evaluations"] + hi_inverse["polynomial_evaluations"],
              "is_full_IEEE_graph_error_bound": False}
    emit("complete.return", result)
    need(root[0] <= root[1] and all(result["final_full_score_F_inequalities"]),
         "full score root enclosure")
    need(result["root_width"] <= width_bound and result["root_width"] <= ROOT_WIDTH,
         "fixed root-width qualification, never adaptive")
    return result
