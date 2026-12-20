"""Eight base-2**16 limbs with sign; data arithmetic stays within signed64.

This is an exact portable reference for a future HIA implementation. It makes
no native call and never reconstructs a wide magnitude as a Python integer.
Counters describe named reference operations, not machine instructions.
"""

BASE = 65536
WORDS = 8
SMALL_MAX = 1 << 25
I64_MAX = 9223372036854775807


def count(counters, key):
    if counters is not None:
        counters[key] = counters.get(key, 0) + 1


def zero():
    return (0,) * WORDS


def validate(value):
    if len(value) != WORDS or any(
        type(x) is not int or not 0 <= x < BASE for x in value
    ):
        raise ValueError("eight canonical nonnegative u16 limbs required")


def from_small(value):
    if type(value) is not int or not 0 <= value <= I64_MAX:
        raise ValueError("nonnegative signed64 input required")
    result = []
    for _ in range(WORDS):
        result.append(value % BASE)
        value //= BASE
    return tuple(result)


def compare(left, right, counters=None):
    count(counters, "wide_compare_calls")
    validate(left)
    validate(right)
    for a, b in zip(reversed(left), reversed(right), strict=True):
        if a != b:
            return 1 if a > b else -1
    return 0


def add(left, right, counters=None):
    count(counters, "wide_add_calls")
    validate(left)
    validate(right)
    result, carry = [], 0
    for a, b in zip(left, right, strict=True):
        total = a + b + carry  # 0..2*BASE-1
        result.append(total % BASE)
        carry = total // BASE
    if carry:
        raise OverflowError("u128 magnitude addition exceeded eight limbs")
    return tuple(result)


def subtract(left, right, counters=None):
    count(counters, "wide_subtract_calls")
    if compare(left, right, counters) < 0:
        raise ValueError("magnitude subtraction requires left >= right")
    result, borrow = [], 0
    for a, b in zip(left, right, strict=True):
        digit = a - b - borrow  # -BASE..BASE-1
        borrow = int(digit < 0)
        result.append(digit + borrow * BASE)
    if borrow:
        raise ArithmeticError("unexpected final borrow")
    return tuple(result)


def multiply_small(value, factor, counters=None):
    count(counters, "wide_multiply_small_calls")
    validate(value)
    if type(factor) is not int or not 0 <= factor <= SMALL_MAX:
        raise ValueError("factor must be in 0..2**25")
    result, carry = [], 0
    for digit in value:
        total = digit * factor + carry  # <= BASE*2**25-1, strictly below 2**41
        result.append(total % BASE)
        carry = total // BASE
    if carry:
        raise OverflowError("u128 magnitude product exceeded eight limbs")
    return tuple(result)


def shift_word(value, counters=None):
    count(counters, "wide_shift_word_calls")
    validate(value)
    if value[-1]:
        raise OverflowError("u128 word shift exceeded eight limbs")
    return (0,) + tuple(value[:-1])


def signed(sign, magnitude):
    validate(magnitude)
    if (
        type(sign) is not int
        or sign not in (-1, 0, 1)
        or (sign == 0) != (not any(magnitude))
    ):
        raise ValueError("canonical sign/magnitude pair required; no negative zero")
    return sign, tuple(magnitude)


def signed_from_small(value):
    if type(value) is not int or not -I64_MAX <= value <= I64_MAX:
        raise ValueError("safely negatable signed64 input required")
    return signed((value > 0) - (value < 0), from_small(abs(value)))


def signed_add(left, right, counters=None):
    count(counters, "signed_add_calls")
    ls, lm = signed(*left)
    rs, rm = signed(*right)
    if ls == 0:
        return right
    if rs == 0:
        return left
    if ls == rs:
        return signed(ls, add(lm, rm, counters))
    order = compare(lm, rm, counters)
    if order == 0:
        return signed(0, zero())
    if order > 0:
        return signed(ls, subtract(lm, rm, counters))
    return signed(rs, subtract(rm, lm, counters))


def signed_multiply_small(value, factor, counters=None):
    sign, magnitude = signed(*value)
    if type(factor) is not int or not -SMALL_MAX <= factor <= SMALL_MAX:
        raise ValueError("signed factor must have magnitude at most 2**25")
    product = multiply_small(magnitude, abs(factor), counters)
    return signed(sign * ((factor > 0) - (factor < 0)), product)


def signed_compare(left, right, counters=None):
    count(counters, "signed_compare_calls")
    ls, lm = signed(*left)
    rs, rm = signed(*right)
    if ls != rs:
        return 1 if ls > rs else -1
    return ls * compare(lm, rm, counters)


def rounded_clipped_ratio(numerator, denominator, lower, upper, counters=None):
    """Exact floor(N/D + 1/2), clipped, without a wide integer division."""
    count(counters, "quantize_calls")
    validate(denominator)
    if not any(denominator):
        raise ValueError("positive denominator required")
    if (
        type(lower) is not int
        or type(upper) is not int
        or not (-768 <= lower <= upper <= 768)
    ):
        raise ValueError("quantization interval exceeds the proved bounds")
    twice = signed_multiply_small(numerator, 2, counters)
    trace = []
    lo, hi = lower, upper
    while lo < hi:
        middle = lo + (hi - lo) // 2
        coefficient = 2 * middle + 1
        rhs = signed(
            1 if coefficient > 0 else -1,
            multiply_small(denominator, abs(coefficient), counters),
        )
        order = signed_compare(twice, rhs, counters)
        count(counters, "quantize_comparisons")
        trace.append([lo, hi, middle, order])
        if order >= 0:  # Exact half tie chooses the larger integer.
            lo = middle + 1
        else:
            hi = middle
    return lo, trace
