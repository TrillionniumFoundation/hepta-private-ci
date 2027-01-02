"""Bounded u16-limb exact selector for the D5 numerical domain.

No owner, episode authentication, adoption, floating approximation, or HIA
execution. A row's declared t is a scope bound, not proof of its provenance.
"""
from dataclasses import dataclass
from fractions import Fraction
import struct

D5 = 7_372_800
RADIX = 1 << 16
MASK = RADIX - 1
SUM_CAP = 94
TARGET_CAP = 752
INPUT_BYTES = 1088
OUTPUT_BYTES = 512
WORK_BYTES = 22336
INPUT_MAGIC = int.from_bytes(b"HD5INR00", "little")
OUTPUT_MAGIC = int.from_bytes(b"HD5OUTR0", "little")
MAX_QUERIES = 25
BAD_INPUT = (1 << 32) - 1
ARITHMETIC_REFUSAL = (1 << 32) - 2
REASONS = ("uninformative_keep_incumbent", "lower_boundary",
           "upper_boundary", "bracket_and_compare")


class UnsupportedDomain(ValueError):
    pass


class LimbOverflow(ArithmeticError):
    pass


@dataclass(frozen=True)
class Row:
    low_units: int
    high_units: int
    multiplicity: int
    declared_t: int


def _word(value, lower, upper, label):
    if type(value) is not int or not lower <= value <= upper:
        raise UnsupportedDomain(label)
    return value


def exact_units(value):
    """Exact adapter only: the reduced denominator must divide D5."""
    if (type(value) is not Fraction
            or max(value.numerator.bit_length(), value.denominator.bit_length()) > 256
            or not 0 < value <= 1):
        raise UnsupportedDomain("bounded positive Fraction required")
    if D5 % value.denominator:
        raise UnsupportedDomain("denominator does not divide D5; no rounding fallback")
    return value.numerator * (D5 // value.denominator)


def exact_row(low, high, multiplicity, declared_t):
    _word(multiplicity, 1, 256, "multiplicity")
    _word(declared_t, 0, 5, "declared history length")
    return Row(exact_units(low), exact_units(high), multiplicity, declared_t)


def validate(rows, bits, incumbent):
    if type(rows) is not tuple or not 1 <= len(rows) <= 32:
        raise UnsupportedDomain("one to 32 immutable rows required")
    _word(bits, 2, 24, "grid bits")
    scale = 1 << bits
    _word(incumbent, scale // 4, 3 * scale // 4, "incumbent")
    total = 0
    for row in rows:
        if type(row) is not Row:
            raise UnsupportedDomain("exact Row required")
        _word(row.low_units, 1, D5, "low evidence units")
        _word(row.high_units, 1, D5, "high evidence units")
        _word(row.multiplicity, 1, 256, "multiplicity")
        _word(row.declared_t, 0, 5, "declared history length")
        total += row.multiplicity
        if total > 256:
            raise UnsupportedDomain("total multiplicity exceeds 256")
    return scale, total


def encode_input(rows, bits, incumbent):
    _, total = validate(rows, bits, incumbent)
    words = [INPUT_MAGIC, 1, D5, bits, incumbent, len(rows), total, 0]
    for row in rows:
        words.extend((row.low_units, row.high_units, row.multiplicity, row.declared_t))
    words.extend([0] * (136 - len(words)))
    return struct.pack("<136Q", *words)


def decode_input(data):
    if type(data) is not bytes or len(data) != INPUT_BYTES:
        raise UnsupportedDomain("exact input extent")
    words = struct.unpack("<136Q", data)
    if words[:3] != (INPUT_MAGIC, 1, D5) or words[7] != 0:
        raise UnsupportedDomain("input schema or reserved word")
    count = _word(words[5], 1, 32, "row count")
    rows = tuple(Row(*words[8 + 4 * i:12 + 4 * i]) for i in range(count))
    _, total = validate(rows, words[3], words[4])
    if words[6] != total or any(words[8 + 4 * count:]):
        raise UnsupportedDomain("total or noncanonical inactive rows")
    return rows, words[3], words[4]


def limbs(value, capacity):
    if type(capacity) is not int or not 1 <= capacity <= TARGET_CAP:
        raise UnsupportedDomain("limb capacity")
    if type(value) is not int or value < 0 or value.bit_length() > 16 * capacity:
        raise LimbOverflow("integer does not fit the declared limb capacity")
    return tuple((value >> (16 * i)) & MASK for i in range(capacity))


def _check_digits(digits):
    if (type(digits) is not tuple or not 1 <= len(digits) <= TARGET_CAP
            or any(type(x) is not int or not 0 <= x <= MASK for x in digits)):
        raise UnsupportedDomain("canonical fixed-capacity u16 digits required")


def compare(a, b):
    _check_digits(a)
    _check_digits(b)
    if len(a) != len(b):
        raise UnsupportedDomain("same limb capacity required")
    for left, right in zip(reversed(a), reversed(b)):
        if left != right:
            return 1 if left > right else -1
    return 0


def multiply_small(a, factor):
    """Three-diagonal convolution; scalar intermediates are below 2**34.

    Two extra output columns detect all overflow. The source and returned
    tuple are separate. The HIA implementation uses disjoint fixed ranges.
    """
    _check_digits(a)
    _word(factor, 0, (1 << 47) - 1, "small factor")
    factors = (factor & MASK, (factor >> 16) & MASK, factor >> 32)
    out, carry = [], 0
    for i in range(len(a) + 2):
        value = carry
        for j in range(3):
            if 0 <= i - j < len(a):
                value += a[i - j] * factors[j]
        if not 0 <= value < (1 << 34):
            raise LimbOverflow("local convolution bound")
        digit, carry = value & MASK, value >> 16
        if i < len(a):
            out.append(digit)
        elif digit:
            raise LimbOverflow("product exceeds fixed capacity")
    if carry:
        raise LimbOverflow("product carry exceeds fixed capacity")
    return tuple(out)


def add(a, b):
    _check_digits(a)
    _check_digits(b)
    if len(a) != len(b):
        raise UnsupportedDomain("same limb capacity required")
    out, carry = [], 0
    for left, right in zip(a, b):
        value = left + right + carry
        out.append(value & MASK)
        carry = value >> 16
    if carry:
        raise LimbOverflow("sum exceeds fixed capacity")
    return tuple(out)


def subtract(a, b):
    _check_digits(a)
    _check_digits(b)
    if len(a) != len(b):
        raise UnsupportedDomain("same limb capacity required")
    out, borrow = [], 0
    for left, right in zip(a, b):
        value = left + RADIX - right - borrow
        out.append(value & MASK)
        borrow = int(value < RADIX)
    if borrow:
        raise LimbOverflow("negative magnitude subtraction")
    return tuple(out)


def signed_add(a_sign, a, b_sign, b):
    if (type(a_sign) is not int or type(b_sign) is not int
            or a_sign not in (-1, 0, 1) or b_sign not in (-1, 0, 1)):
        raise UnsupportedDomain("magnitude sign")
    if (a_sign == 0) != (not any(a)) or (b_sign == 0) != (not any(b)):
        raise UnsupportedDomain("noncanonical signed zero")
    if a_sign == b_sign:
        return a_sign, add(a, b)
    order = compare(a, b)
    if order > 0:
        return a_sign, subtract(a, b)
    if order < 0:
        return b_sign, subtract(b, a)
    return 0, tuple(0 for _ in a)


def numerator(row, word, scale):
    value = (scale - word) * row.low_units + word * row.high_units
    if not 0 < value < (1 << 47):
        raise LimbOverflow("positive numerator bound")
    return value


def slope_sign(rows, word, scale):
    """Return the NLL derivative sign, using S and P without division."""
    p, s = limbs(1, SUM_CAP), limbs(0, SUM_CAP)
    sign = 0
    for row in rows:
        factor = numerator(row, word, scale)
        delta = row.high_units - row.low_units
        term_sign = (delta > 0) - (delta < 0)
        term = multiply_small(p, row.multiplicity * abs(delta))
        sign, s = signed_add(sign, multiply_small(s, factor), term_sign, term)
        if s[93] != 0:
            raise LimbOverflow("S magnitude exceeds the proved 1488-bit bound")
        p = multiply_small(p, factor)
    return -sign


def objective(rows, word, scale):
    value = limbs(1, TARGET_CAP)
    for row in rows:
        factor = numerator(row, word, scale)
        for _ in range(row.multiplicity):
            value = multiply_small(value, factor)
    return value


def select(rows, bits, incumbent):
    scale, _ = validate(rows, bits, incumbent)
    queries = []

    def query(word):
        if len(queries) >= MAX_QUERIES:
            raise LimbOverflow("derivative-query bound")
        sign = slope_sign(rows, word, scale)
        queries.append((word, sign))
        return sign

    lower, upper = scale // 4, 3 * scale // 4
    if all(row.low_units == row.high_units for row in rows):
        candidates, reason = (incumbent,), 0
    elif query(lower) >= 0:
        candidates, reason = (lower,), 1
    elif query(upper) <= 0:
        candidates, reason = (upper,), 2
    else:
        while upper - lower > 1:
            middle = (lower + upper) // 2
            if query(middle) < 0:
                lower = middle
            else:
                upper = middle
        candidates, reason = (lower, upper), 3
    left = objective(rows, candidates[0], scale)
    right = objective(rows, candidates[1], scale) if len(candidates) == 2 else None
    order = compare(left, right) if right is not None else None
    if right is None or order > 0:
        winner = candidates[0]
    elif order < 0:
        winner = candidates[1]
    else:
        winner = min(candidates, key=lambda word: (abs(word - incumbent), word))
    return {"word": winner, "bits": bits, "reason_code": reason,
            "reason": REASONS[reason], "queries": tuple(queries),
            "candidates": candidates, "comparison": order,
            "left_product": left, "right_product": right}


def encode_output(result):
    queries, candidates = result["queries"], result["candidates"]
    if len(queries) > MAX_QUERIES or len(candidates) not in (1, 2):
        raise LimbOverflow("output inventory")
    words = [0] * 64
    words[:10] = [OUTPUT_MAGIC, 1, result["bits"], result["word"],
                  result["reason_code"], len(queries), len(candidates),
                  0 if result["comparison"] is None else result["comparison"] + 2,
                  candidates[0], candidates[1] if len(candidates) == 2 else 0]
    for i, (word, sign) in enumerate(queries):
        words[10 + 2 * i:12 + 2 * i] = [word, sign + 1]
    words[60] = 1
    return struct.pack("<64Q", *words)
