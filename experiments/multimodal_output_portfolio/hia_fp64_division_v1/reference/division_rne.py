"""Independent bounded integer oracle, never a native/runtime fallback.

SOURCE_ONLY: importing this module defines functions; no reference entry runs.
The raw operation canonicalizes every NaN to 0x7ff8000000000000.
"""
EXP = 0x7ff0000000000000
FRAC = 0x000fffffffffffff
SIGN = 0x8000000000000000
QNAN = 0x7ff8000000000000
MAX_CALLS = 256
MAX_BITS = 8192
MAX_OPERATIONS = 8192


class Budget:
    def __init__(self):
        self.calls = 0
        self.operations = 0
        self.max_bits = 0

    def tick(self, *values):
        self.operations += 1
        self.max_bits = max(self.max_bits,
                            max((abs(x).bit_length() for x in values), default=0))
        if self.operations > MAX_OPERATIONS or self.max_bits > MAX_BITS:
            raise ArithmeticError("exact division reference budget")

    def enter(self):
        self.calls += 1
        if self.calls > MAX_CALLS:
            raise ArithmeticError("exact division reference call cap")


def word(value):
    if type(value) is not int or not 0 <= value < (1 << 64):
        raise ValueError("exact u64 word required")
    return value


def finite(value):
    return value & EXP != EXP


def _finite_parts(value):
    exponent = (value >> 52) & 2047
    fraction = value & FRAC
    return (fraction, -1074) if exponent == 0 else (
        (1 << 52) | fraction, exponent - 1075)


def division_word(numerator, denominator, budget):
    """Return (exact IEEE word, integer audit) for all two-u64 inputs."""
    budget.enter()
    a, b = word(numerator), word(denominator)
    budget.tick(a, b)
    sign = (a ^ b) & SIGN
    am, bm = a & ~SIGN, b & ~SIGN
    nan_a = (a & EXP) == EXP and (a & FRAC) != 0
    nan_b = (b & EXP) == EXP and (b & FRAC) != 0
    audit = {"numerator_hex": f"{a:016x}", "denominator_hex": f"{b:016x}"}

    def finish(result, category):
        audit.update(result_hex=f"{result:016x}", category=category)
        return result, audit

    if nan_a or nan_b or (am == 0 and bm == 0) or (am == EXP and bm == EXP):
        return finish(QNAN, "canonical_nan")
    if am == EXP or bm == 0:
        return finish(sign | EXP, "signed_infinity")
    if am == 0 or bm == EXP:
        return finish(sign, "signed_zero")

    n, ea = _finite_parts(a)
    d, eb = _finite_parts(b)
    e = ea - eb
    budget.tick(n, d, e)
    k = n.bit_length() - d.bit_length()
    if k >= 0:
        aligned = d << k
        budget.tick(aligned)
        if n < aligned:
            k -= 1
    else:
        aligned = n << (-k)
        budget.tick(aligned)
        if aligned < d:
            k -= 1
    leading_exponent = k + e
    quantum = max(leading_exponent - 52, -1074)
    shift = e - quantum
    if abs(shift) > 4096:
        raise ArithmeticError("proved division shift bound violated")
    scaled_n = n << shift if shift >= 0 else n
    scaled_d = d if shift >= 0 else d << (-shift)
    budget.tick(leading_exponent, quantum, shift, scaled_n, scaled_d)
    quotient, remainder = divmod(scaled_n, scaled_d)
    twice_remainder = 2 * remainder
    round_up = twice_remainder > scaled_d or (
        twice_remainder == scaled_d and quotient & 1)
    budget.tick(quotient, remainder, twice_remainder)
    rounded = quotient + int(bool(round_up))
    budget.tick(rounded)
    audit.update(n=str(n), d=str(d), ea=ea, eb=eb, e=e,
                 ratio_floor_log2=k, leading_exponent=leading_exponent,
                 quantum=quantum, shift=shift, scaled_n=str(scaled_n),
                 scaled_d=str(scaled_d), quotient=str(quotient),
                 remainder=str(remainder), rounded=str(rounded),
                 tie=(twice_remainder == scaled_d), round_up=bool(round_up))
    if rounded == 0:
        return finish(sign, "rounded_signed_zero")
    result_exponent = rounded.bit_length() - 1 + quantum
    if result_exponent > 1023:
        return finish(sign | EXP, "rounded_overflow")
    if result_exponent < -1022:
        if quantum != -1074 or not 0 < rounded < (1 << 52):
            raise AssertionError("subnormal encoding invariant")
        return finish(sign | rounded, "subnormal")
    significand = rounded
    if significand.bit_length() > 53:
        if significand != (1 << 53):
            raise AssertionError("single carry invariant")
        significand >>= 1
    if not (1 << 52) <= significand < (1 << 53):
        raise AssertionError("normal significand invariant")
    result = sign | ((result_exponent + 1023) << 52) | (significand - (1 << 52))
    return finish(result, "normal")


def positive_denominator_leaf(numerator, denominator, budget):
    """Core status/result only; external ABI validation is a separate layer."""
    a, b = word(numerator), word(denominator)
    if not finite(a) or not finite(b):
        return 2, None, {"division_called": False, "reason": "nonfinite_input"}
    if b == 0 or (b & SIGN):
        return 4, None, {"division_called": False, "reason": "nonpositive_denominator"}
    result, audit = division_word(a, b, budget)
    audit["division_called"] = True
    if not finite(result):
        return 3, None, audit
    return 0, result, audit
