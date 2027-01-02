"""Extend the original Budget counter to meter this package's integer work.

No core file or limit is changed. Every original Budget.op and each explicit
integer primitive below increments one shared original operations counter.
The receipt states the expanded scope rather than claiming Budget.op alone.
"""
from tools.parameter_field.hierarchical_probability_v1.arithmetic import (
    Budget, MAX_TEMP_BITS, MAX_VALUE_BITS, bits, require)


class MeteredBudget(Budget):
    def __init__(self, limit=2_000_000):
        super().__init__(limit)
        self.auxiliary = {"integer_divmod": 0, "integer_shift": 0, "integer_bit_length": 0}

    def _charge(self, kind, operands):
        for value in operands:
            require(type(value) is int, "integer primitive operand")
            self.value(value)
        self.operations += 1
        self.auxiliary[kind] += 1
        require(self.operations <= self.limit, "operation budget exhausted")
        require(sum(abs(v).bit_length() for v in operands) + 1 <= MAX_TEMP_BITS,
                "integer primitive temporary bits")

    def integer_divmod(self, numerator, denominator):
        require(type(numerator) is int and type(denominator) is int
                and numerator >= 0 and denominator > 0, "positive integer division")
        self._charge("integer_divmod", (numerator, denominator))
        quotient, remainder = divmod(numerator, denominator)
        self.value(quotient)
        self.value(remainder)
        return quotient, remainder

    def integer_shift(self, value, exponent):
        require(type(value) is int and value >= 0 and type(exponent) is int
                and 0 <= exponent < MAX_VALUE_BITS, "bounded nonnegative shift")
        self._charge("integer_shift", (value, exponent))
        require(value.bit_length() + exponent <= MAX_VALUE_BITS, "shift result bits")
        result = value << exponent
        self.value(result)
        return result

    def integer_bit_length(self, value):
        require(type(value) is int and value > 0, "positive bit-length input")
        self._charge("integer_bit_length", (value,))
        return value.bit_length()

    def receipt(self):
        result = super().receipt()
        result.update(auxiliary_integer_operations=dict(self.auxiliary),
                      original_budget_op_calls=self.operations-sum(self.auxiliary.values()),
                      operation_scope="Original Budget.op calls plus this package's metered integer divmod/shift/bit_length; one unchanged 2m maximum. Core codec host loops/parsing/hash/IO retain the original wall-accounted scope.")
        return result

