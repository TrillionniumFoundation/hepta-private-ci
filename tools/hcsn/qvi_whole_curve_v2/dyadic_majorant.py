"""Exact outward rounding of nonnegative rational upper bounds."""
from fractions import Fraction as F


def floor_log2_positive(value):
    if not isinstance(value, F) or value <= 0:
        raise ValueError("positive Fraction required")
    n, d = value.numerator, value.denominator
    e = n.bit_length() - d.bit_length()
    if (n < (d << e)) if e >= 0 else ((n << -e) < d):
        e -= 1
    return e


def outward_dyadic(value, precision_bits):
    if not isinstance(value, F) or value < 0:
        raise ValueError("nonnegative Fraction required")
    if not isinstance(precision_bits, int) or not 16 <= precision_bits <= 256:
        raise ValueError("precision outside reviewed 16..256 range")
    if value == 0:
        return value
    q = floor_log2_positive(value) - precision_bits + 1
    n, d = value.numerator, value.denominator
    if q >= 0:
        divisor = d << q
        return F(((n + divisor - 1) // divisor) << q)
    numerator = n << -q
    return F((numerator + d - 1) // d, 1 << -q)


class MajorantRounder:
    def __init__(self, precision_bits, budget, work):
        # Validate before accepting even an all-zero graph.
        outward_dyadic(F(0), precision_bits)
        self.precision_bits, self.budget, self.work = precision_bits, budget, work
        self.calls, self.changed, self.pre_round_max_bits = 0, 0, 0

    def tree(self, value):
        if isinstance(value, F):
            self.budget.check(value)
            size = max(value.numerator.bit_length(), value.denominator.bit_length())
            self.pre_round_max_bits = max(self.pre_round_max_bits, size)
            self.calls += 1
            self.work["outward_rounding_calls"] = self.work.get("outward_rounding_calls", 0) + 1
            result = outward_dyadic(value, self.precision_bits)
            if result != value:
                self.changed += 1
                self.work["outward_rounding_changes"] = self.work.get("outward_rounding_changes", 0) + 1
            if result < value:
                raise AssertionError("outward bound contracted")
            self.budget.check(result)
            return result
        if isinstance(value, tuple):
            return tuple(self.tree(x) for x in value)
        if isinstance(value, list):
            return [self.tree(x) for x in value]
        if isinstance(value, dict):
            return {key: self.tree(x) for key, x in value.items()}
        raise TypeError("only rational bound trees may be rounded")

