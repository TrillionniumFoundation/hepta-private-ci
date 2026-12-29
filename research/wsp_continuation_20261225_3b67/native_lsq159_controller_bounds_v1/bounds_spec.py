"""Unexecuted integer/interval specification for a future HIA LS159 controller.

This is not a solver, an independent oracle, an execution/adoption authority, or
a qualified HIA implementation.  There is no file, model, provider or TEST API.
The injected RNE callback is an arithmetic dependency, not source authentication.
Only definitions are prepared.  No fixture or arithmetic function is run here.
"""

DIM, BLOCKS, COUNT = 53, 3, 159
SIGN = 1 << 63
MAG = SIGN - 1
EXP = 0x7FF0000000000000
MAX_FINITE = 0x7FEFFFFFFFFFFFFF
FRAC = (1 << 52) - 1
SCALE_BITS = 1074
SQUARE_BITS = 2148
M_SCALED = 1 << 1057  # (1/131072) * 2**1074; source-proved lower bound.
NORM_BITS = 4204
WIDE_BITS = 16896  # 528 limbs of 32 bits, not the norm's 132 limbs.


class BoundsRefusal(ValueError):
    pass


def need(condition, code):
    if not condition:
        raise BoundsRefusal(code)


def finite_word(word):
    need(type(word) is int and 0 <= word < (1 << 64), "WORD_DOMAIN")
    need((word & EXP) != EXP, "NONFINITE_WORD")
    return word


def positive_word(word):
    finite_word(word)
    need(word >> 63 == 0 and word != 0, "POSITIVE_WORD")
    return word


def lambda_word(word):
    finite_word(word)
    need(word >> 63 == 0, "LAMBDA_SIGNBIT_ZERO")  # Reject -0 before identity.
    return word


def compare_words(left, right):
    finite_word(left)
    finite_word(right)
    a = 0 if (left & MAG) == 0 else left
    b = 0 if (right & MAG) == 0 else right
    if a == b:
        return 0
    if (a >> 63) != (b >> 63):
        return -1 if a >> 63 else 1
    return (-1 if a > b else 1) if a >> 63 else (-1 if a < b else 1)


def next_down(word):
    finite_word(word)
    if (word & MAG) == 0:
        return SIGN | 1
    if word >> 63:
        need((word & MAG) != MAX_FINITE, "OUTWARD_NEGATIVE_INFINITY")
        return word + 1
    return word - 1


def next_up(word):
    finite_word(word)
    if (word & MAG) == 0:
        return 1
    if word >> 63:
        return word - 1
    need(word != MAX_FINITE, "OUTWARD_POSITIVE_INFINITY")
    return word + 1


def rne_word(rne, operation, left, right):
    """Callback contract: (status:int, word:int); status 0 alone is a word.

    A future driver must preserve callback prefixes on exception.  No incomplete
    invocation count is inferred from this specification's exception path.
    """
    need(operation in ("add", "multiply"), "OPERATION_DOMAIN")
    finite_word(left)
    finite_word(right)
    result = rne(operation, left, right)
    need(type(result) is tuple and len(result) == 2, "RNE_RESULT_SCHEMA")
    status, word = result
    need(type(status) is int and status == 0, "RNE_COMPLETED_REFUSAL")
    return finite_word(word)


def enclosing_product(rne, left, right):
    rounded = rne_word(rne, "multiply", left, right)
    return next_down(rounded), next_up(rounded)


def add_intervals(rne, left, right):
    need(compare_words(left[0], left[1]) <= 0
         and compare_words(right[0], right[1]) <= 0, "INTERVAL_ORDER")
    lower = next_down(rne_word(rne, "add", left[0], right[0]))
    upper = next_up(rne_word(rne, "add", left[1], right[1]))
    need(compare_words(lower, upper) <= 0, "INTERVAL_INVARIANT")
    return lower, upper


def residual_row(g_words, b_word, x_words, index, lam_word, rne):
    """53 original G products, a separate lambda product, then minus b.

    Successful return costs exactly 54 RN multiplications + 110 RN additions.
    No rounded G_ii+lambda word is accepted as a replacement target matrix.
    """
    need(type(index) is int and 0 <= index < DIM, "ROW_INDEX")
    need(len(g_words) == DIM and len(x_words) == DIM, "ROW_EXTENT")
    for value in tuple(g_words) + tuple(x_words) + (b_word,):
        finite_word(value)
    lambda_word(lam_word)
    interval = (0, 0)
    for coefficient, value in zip(g_words, x_words):
        interval = add_intervals(rne, interval,
                                 enclosing_product(rne, coefficient, value))
    interval = add_intervals(rne, interval,
                             enclosing_product(rne, lam_word, x_words[index]))
    negative_b = b_word ^ SIGN
    interval = (next_down(rne_word(rne, "add", interval[0], negative_b)),
                next_up(rne_word(rne, "add", interval[1], negative_b)))
    need(compare_words(interval[0], interval[1]) <= 0, "FINAL_INTERVAL_ORDER")
    return interval


def residual159(g_blocks, b_words, x_words, lam_word, rne):
    need(len(g_blocks) == BLOCKS and len(b_words) == COUNT
         and len(x_words) == COUNT, "PROBLEM_EXTENT")
    for block in g_blocks:
        need(len(block) == DIM and all(len(row) == DIM for row in block),
             "GRAM_EXTENT")
    intervals = []
    for a in range(BLOCKS):
        xs = x_words[a * DIM:(a + 1) * DIM]
        for i in range(DIM):
            intervals.append(residual_row(g_blocks[a][i], b_words[a * DIM + i],
                                          xs, i, lam_word, rne))
    return tuple(intervals)  # Complete only: 26076 RN calls, not a prefix count.


def magnitude_scaled(word):
    """Exact |word| * 2**1074 as an integer; no rounded multiplication."""
    finite_word(word)
    exponent, fraction = (word >> 52) & 2047, word & FRAC
    significand = fraction if exponent == 0 else fraction | (1 << 52)
    shift = 0 if exponent == 0 else exponent - 1
    result = significand << shift
    need(result.bit_length() <= 2098, "MAGNITUDE_CAP")
    return result


def square_sum_scaled(words):
    """Specification only; future HIA must use the independent limb algorithm."""
    need(len(words) == COUNT, "NORM159_EXTENT")
    result = 0
    for word in words:
        value = magnitude_scaled(word)
        result += value * value
    need(result.bit_length() <= NORM_BITS, "NORM_CAP")
    return result


def residual_square_upper_scaled(intervals):
    need(len(intervals) == COUNT, "RESIDUAL159_EXTENT")
    magnitudes = []
    for interval in intervals:
        need(type(interval) is tuple and len(interval) == 2, "INTERVAL_SCHEMA")
        lower, upper = interval
        need(compare_words(lower, upper) <= 0, "INTERVAL_ORDER")
        magnitudes.append(max(lower & MAG, upper & MAG))
    return square_sum_scaled(magnitudes)


def nonnegative(value, bits, code):
    need(type(value) is int and 0 <= value and value.bit_length() <= bits, code)
    return value


def direction_from_scaled(s, q_upper, work_squared, lam_word):
    """Classify a true solution from trusted exact S and an outward Q upper.

    These integer inputs are content, not evidence of their external provenance.
    The public future entry must derive them from the same actual vector/packet.
    """
    nonnegative(s, NORM_BITS, "S_DOMAIN")
    nonnegative(q_upper, NORM_BITS, "Q_UPPER_DOMAIN")
    nonnegative(work_squared, 4196, "WORK_SQUARED_DOMAIN")
    need(work_squared > 0, "WORK_RADIUS_POSITIVE")
    lambda_word(lam_word)
    denominator_scaled = M_SCALED + magnitude_scaled(lam_word)
    need(denominator_scaled.bit_length() <= 2098, "DENOMINATOR_CAP")
    d2 = denominator_scaled * denominator_scaled
    shifted_q = q_upper << SQUARE_BITS
    inside_side = work_squared >= s
    numerator = abs(work_squared - s) * d2 - shifted_q
    left = numerator * numerator if numerator >= 0 else None
    factor = s if inside_side else work_squared
    right = (4 * factor * q_upper * d2) << SQUARE_BITS
    if left is not None:
        nonnegative(left, WIDE_BITS, "CLASSIFIER_LEFT_CAP")
    nonnegative(right, WIDE_BITS, "CLASSIFIER_RIGHT_CAP")
    if inside_side and numerator >= 0 and left >= right:
        classification = "INSIDE"
    elif not inside_side and numerator > 0 and left > right:
        classification = "OUTSIDE"
    else:
        classification = "STRADDLE"
    return {"classification": classification,
            "denominator_scaled": denominator_scaled,
            "comparison_numerator": numerator,
            "comparison_left": left, "comparison_right": right,
            "actual_squared_scaled": s, "residual_upper_squared_scaled": q_upper,
            "work_squared_scaled": work_squared}


def feasible_gap(s, q_upper, radius_squared, lam_word, epsilon_word=None):
    nonnegative(s, NORM_BITS, "S_DOMAIN")
    nonnegative(q_upper, NORM_BITS, "Q_UPPER_DOMAIN")
    nonnegative(radius_squared, 4196, "RADIUS_SQUARED_DOMAIN")
    need(radius_squared > 0, "RADIUS_POSITIVE")
    lambda_word(lam_word)
    if epsilon_word is not None:
        lambda_word(epsilon_word)  # Same signbit-zero finite domain, not a lambda.
    if s > radius_squared:
        return {"actual_ball": False, "gap_numerator": None,
                "gap_denominator": None, "epsilon_pass": None}
    lam = magnitude_scaled(lam_word)
    d = M_SCALED + lam
    numerator = lam * (radius_squared - s) * d + (q_upper << SQUARE_BITS)
    denominator = d << (3 * SCALE_BITS)
    nonnegative(numerator, 8448, "GAP_NUMERATOR_CAP")
    nonnegative(denominator, 5344, "GAP_DENOMINATOR_CAP")
    epsilon_pass = None
    if epsilon_word is not None:
        upper = (magnitude_scaled(epsilon_word) * d) << SQUARE_BITS
        epsilon_pass = numerator <= upper
    return {"actual_ball": True, "gap_numerator": numerator,
            "gap_denominator": denominator, "epsilon_pass": epsilon_pass}


def bounds_from_intervals(x_words, intervals, lam_word, radius_word,
                         work_radius_word, epsilon_word=None):
    """No source authentication; intervals must come from residual159 above."""
    positive_word(radius_word)
    positive_word(work_radius_word)
    need(compare_words(work_radius_word, radius_word) <= 0, "WORK_WITHIN_RADIUS")
    s = square_sum_scaled(x_words)
    q_upper = residual_square_upper_scaled(intervals)
    radius_scaled = magnitude_scaled(radius_word)
    work_scaled = magnitude_scaled(work_radius_word)
    direction = direction_from_scaled(s, q_upper, work_scaled * work_scaled, lam_word)
    gap = feasible_gap(s, q_upper, radius_scaled * radius_scaled,
                       lam_word, epsilon_word)
    need(direction["classification"] != "INSIDE" or gap["actual_ball"],
         "INSIDE_IMPLIES_ACTUAL_BALL")
    return {"schema": "hepta.lsq159.controller-bounds-spec.v1",
            "lambda_word": lam_word, "radius_word": radius_word,
            "work_radius_word": work_radius_word, "epsilon_word": epsilon_word,
            "matrix_lower_bound": "1/131072", **direction, **gap,
            "source_authentication_performed": False,
            "decision": None, "adoption_authority": None}


def complete_bounds(g_blocks, b_words, x_words, lam_word, radius_word,
                    work_radius_word, rne, epsilon_word=None):
    intervals = residual159(g_blocks, b_words, x_words, lam_word, rne)
    return bounds_from_intervals(x_words, intervals, lam_word, radius_word,
                                 work_radius_word, epsilon_word)


def floor_exponent(word):
    positive_word(word)
    exponent, fraction = (word >> 52) & 2047, word & FRAC
    return exponent - 1023 if exponent else fraction.bit_length() - 1 - SCALE_BITS


def analytic_high(b_words, work_radius_word):
    need(len(b_words) == COUNT, "RHS159_EXTENT")
    positive_word(work_radius_word)
    for word in b_words:
        finite_word(word)
    maximum = max(word & MAG for word in b_words)
    if maximum == 0:
        return {"kind": "ZERO_RHS", "high_word": None, "exponent": None}
    exponent = max(0, floor_exponent(maximum) + 5 - floor_exponent(work_radius_word))
    if exponent > 1023:
        return {"kind": "FINITE_HIGH_NOT_CERTIFIED", "high_word": None,
                "exponent": exponent}
    return {"kind": "ANALYTIC_TRUE_INSIDE", "high_word": (exponent + 1023) << 52,
            "exponent": exponent}
