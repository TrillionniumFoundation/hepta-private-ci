"""Fixed exact arithmetic for the predeclared finite critic qualification."""
from fractions import Fraction as F

LOG_TERMS = 32


def need(condition, message):
    if not condition:
        raise ValueError(message)


def log_interval(x):
    """No float/log/exp: a 32-term rational series and geometric remainder."""
    need(isinstance(x, F) and x > 0, "positive_fraction_log_argument")
    u = (x - 1) / (x + 1)
    partial = 2 * sum((u ** (2 * j + 1) / (2 * j + 1)
                       for j in range(LOG_TERMS)), F(0))
    tail = 2 * abs(u) ** 65 / (65 * (1 - u * u))
    return partial - tail, partial + tail


def absolute_interval(interval):
    lo, hi = interval
    need(lo <= hi, "ordered_interval")
    return (F(0) if lo <= 0 <= hi else min(abs(lo), abs(hi)),
            max(abs(lo), abs(hi)))


def log_bound(x):
    need(x > 0, "positive_log_residual")
    return abs(x - 1) / min(x, F(1))


def encode(value):
    """Every rational retains both exact numerator and denominator."""
    if isinstance(value, F):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if isinstance(value, dict):
        return {str(k): encode(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(v) for v in value]
    return value
