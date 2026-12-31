"""SOURCE_ONLY: four-atom native F_1/4 to the unchanged delta=1 profile.

This exports a frozen point only. No straight-through gradient, H inverse,
native call, isqrt, or model execution is implemented in this bridge.
"""
from fractions import Fraction

D = 1024


def rational(value):
    if type(value) is not Fraction:
        raise TypeError("exact Fraction; binary64 must be explicitly lifted")
    return value


def nearest_word(value):
    rational(value)
    if value < 0:
        raise ValueError("nonnegative quantity")
    shifted = D * value + Fraction(1, 2)
    return shifted.numerator // shifted.denominator


def probability_words(probabilities):
    p = tuple(rational(x) for x in probabilities)
    if not 1 <= len(p) <= 4 or any(x < 0 for x in p) or sum(p) != 1:
        raise ValueError("one complete normalized law with at most four atoms")
    scaled = tuple(D * x for x in p)
    base = [x.numerator // x.denominator for x in scaled]
    remainder = D - sum(base)
    order = sorted(range(len(p)), key=lambda i: (-(scaled[i] - base[i]), i))
    for i in order[:remainder]:
        base[i] += 1
    return tuple(base)


def prepare_point(probabilities, continuation, costs, beta):
    p = tuple(rational(x) for x in probabilities)
    values = tuple(rational(x) for x in continuation)
    c = tuple(rational(x) for x in costs)
    beta = rational(beta)
    if not 1 <= len(p) <= 4 or len(values) != len(p) or len(c) != len(p):
        raise ValueError("one complete joint event table, never four marginals")
    if beta < 0 or any(x < 0 for x in c):
        raise ValueError("fixed nonnegative beta and same-event costs")
    shift = max(values)
    deficits = tuple(shift - x for x in values)
    if any(x > 1 for x in deficits) or any(x > Fraction(1, 4) for x in c):
        raise ValueError("UNSUPPORTED_NATIVE_DOMAIN; no clipping or rescaling")
    pwords = probability_words(p)
    lwords = tuple(nearest_word(x) for x in deficits)
    cwords = tuple(nearest_word(x) for x in c)
    padding = 4 - len(p)
    rows = tuple((x, 0, 0, 0) for x in lwords) + ((0, 0, 0, 0),) * padding
    native_words = (
        *pwords, *((0,) * padding),
        D, 0, 0, 0,
        *(x for row in rows for x in row),
        *cwords, *((0,) * padding),
    )
    rounded_p = tuple(Fraction(x, D) for x in pwords)
    original_y = tuple(v - cost for v, cost in zip(values, c))
    rounded_y = tuple(shift - Fraction(l + cost, D)
                      for l, cost in zip(lwords, cwords))
    span = max((*original_y, *rounded_y)) - min((*original_y, *rounded_y))
    if beta * span > 1:
        raise ValueError("outside the common original-F monotone box")
    tv = sum(abs(a - b) for a, b in zip(p, rounded_p)) / 2
    point_error = max(abs(a - b) for a, b in zip(original_y, rounded_y))
    error = point_error + (span + beta * span * span / 2) * tv
    return {
        "native_words": native_words, "atoms": len(p),
        "original_probabilities": p, "rounded_probabilities": rounded_p,
        "original_continuation": values, "original_costs": c,
        "cash_shift": shift, "beta": beta, "delta": Fraction(1),
        "payoff_error": point_error, "probability_tv_error": tv,
        "rhs_quantization_error": error,
        "native_allocation_role": "single_continuation_deficit_channel",
        "native_allocation_is_resource_control": False,
        "gradient_bridge": "FORBIDDEN: forward frozen-point adapter only",
    }


def join_native_output(prepared, output_words):
    """Check a saved/native return against exactly this 28-word request.

    All verification is integer arithmetic; no new sqrt or H is calculated.
    A successful join is a forward-point interval, not a model-gradient result.
    """
    rebuilt = prepare_point(
        prepared["original_probabilities"], prepared["original_continuation"],
        prepared["original_costs"], prepared["beta"]
    )
    if prepared != rebuilt:
        raise ValueError("the complete point preparation must match its inputs")
    words = tuple(output_words)
    inputs = tuple(prepared["native_words"])
    if (len(words) != 12 or len(inputs) != 28
            or any(type(v) is not int or not 0 <= v < (1 << 64)
                   for v in (*words, *inputs))):
        raise ValueError("exact uint64 ABI request/response shape")
    p, alpha = inputs[:4], inputs[4:8]
    losses = tuple(inputs[8 + 4 * j:12 + 4 * j] for j in range(4))
    costs = inputs[24:28]
    if (sum(p) != D or sum(alpha) != D or any(v > D for v in p + alpha)
            or any(v > D for row in losses for v in row)
            or any(v > D // 4 for v in costs)):
        raise ValueError("original D1024 input domain")
    t = tuple(sum(a * loss for a, loss in zip(alpha, row)) + D * c
              for row, c in zip(losses, costs))
    m1 = sum(a * b for a, b in zip(p, t))
    m2 = sum(a * b * b for a, b in zip(p, t))
    variance_numerator = D * m2 - m1 * m1
    n = D ** 6 + variance_numerator
    k = words[8]
    if variance_numerator < 0 or not k * k <= n < (k + 1) * (k + 1):
        raise ArithmeticError("saved floor-root squared inequalities")
    magnitude = 4 * m1 + (k - D ** 3)
    expected = (*t, m1, m2, variance_numerator, n, k,
                magnitude + 1, magnitude, 4 * D ** 3)
    if words != expected or k < D ** 3:
        raise ArithmeticError("complete native moment/root/endpoint identity")
    beta = rational(prepared["beta"])
    shift = rational(prepared["cash_shift"])
    error = rational(prepared["rhs_quantization_error"])
    if beta < 0 or error < 0 or prepared["delta"] != 1:
        raise ValueError("same fixed delta=1 and nonnegative beta/error")
    mean = Fraction(-m1, D ** 3)
    quarter_lower = Fraction(-words[9], words[11])
    quarter_upper = Fraction(-words[10], words[11])
    # Exact affine dependence on beta; the mean coefficient may be negative,
    # but mean is exact, and 4*beta is nonnegative.
    lower = shift + (1 - 4 * beta) * mean + 4 * beta * quarter_lower
    upper = shift + (1 - 4 * beta) * mean + 4 * beta * quarter_upper
    return {
        "quantized_rhs_interval": (lower, upper),
        "original_rhs_interval": (lower - error, upper + error),
        "native_root_interval_width": beta / D ** 3,
        "quantization_error": error,
        "H_applied": False,
        "machine_softmax_or_model_error_included": False,
        "automatic_gradient": None,
        "cash_shift_added_before_H_only": True,
    }
