"""Integer reference for bounded Q28 inference primitives, not a BP operator."""

Q = 1 << 28
MAX_INPUT = 4 * Q
I64_MIN = -(1 << 63)
I64_MAX = (1 << 63) - 1
COEFFICIENTS = (268435456, -268435456, 134217728, -44739243,
                11184811, -2236962, 372827)


class DomainError(ValueError):
    """The encoded margin is outside the proved interval [0, 4]."""


def _i64(value):
    if type(value) is not int:
        raise TypeError("an exact Python int is required")
    if not I64_MIN <= value <= I64_MAX:
        raise OverflowError("signed i64 overflow")
    return value


def _operation(name, left, right, observe=None):
    _i64(left)
    _i64(right)
    if name == "add":
        value = left + right
    elif name == "sub":
        value = left - right
    elif name == "mul":
        value = left * right
    elif name == "div":
        if right == 0:
            raise ZeroDivisionError("integer division by zero")
        value = abs(left) // abs(right)
        if (left < 0) != (right < 0):
            value = -value
    else:
        raise ValueError("unknown reference operation")
    _i64(value)
    if observe is not None:
        observe(name, left, right, value)
    return value


def exp_negative_q28(encoded_margin, observe=None):
    """Guard first; use six Horner steps and four truncate-zero squarings."""
    _i64(encoded_margin)
    if not 0 <= encoded_margin <= MAX_INPUT:
        raise DomainError("encoded margin must be in [0, 4 * 2**28]")
    x = _operation("div", encoded_margin, 16, observe)
    p = COEFFICIENTS[6]
    for coefficient in reversed(COEFFICIENTS[:6]):
        product = _operation("mul", p, x, observe)
        scaled = _operation("div", product, Q, observe)
        p = _operation("add", coefficient, scaled, observe)
    p = min(Q, max(0, p))
    for _ in range(4):
        product = _operation("mul", p, p, observe)
        p = _operation("div", product, Q, observe)
    return p


def call_q28(encoded_margin, observe=None):
    """Return Q28 approximation of s + exp(-s) - 1, for encoded s in [0,4]."""
    exponential = exp_negative_q28(encoded_margin, observe)
    total = _operation("add", encoded_margin, exponential, observe)
    return max(0, _operation("sub", total, Q, observe))


def risk_q28(encoded_margin, observe=None):
    """Return Q28 approximation of (1+s) exp(-s), for encoded s in [0,4]."""
    exponential = exp_negative_q28(encoded_margin, observe)
    total = _operation("add", Q, encoded_margin, observe)
    product = _operation("mul", total, exponential, observe)
    return min(Q, _operation("div", product, Q, observe))


def workload_inputs():
    """Deterministic, predeclared arithmetic cases; no random holdout claim."""
    values = {8, 16, 17, 31, 32, 33, 63, 64, 65}
    for numerator in range(17):
        anchor = numerator * Q // 4
        for offset in (-15, -1, 0, 1, 15):
            value = anchor + offset
            if 0 <= value <= MAX_INPUT:
                values.add(value)
    invalid = [I64_MIN, -1, MAX_INPUT + 1, I64_MAX]
    return sorted(values), invalid
