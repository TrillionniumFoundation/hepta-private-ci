"""Exact one-coordinate posterior-ray bounds; no data/model/solver access."""
from dataclasses import dataclass
from fractions import Fraction
from typing import Sequence

MAX_WORD = 0x7F7FFFFF
NEGATIVE_ZERO = 0x80000000
GAMMA = Fraction(99, (1 << 53) - 99)
TINY = Fraction(196, 1 << 1074)


def f32(word: int) -> Fraction:
    """Exact finite nonnegative binary32 decode, identifying signed zeros."""
    if type(word) is not int or not 0 <= word <= 0xFFFFFFFF:
        raise ValueError("Raw uint32 required")
    if word == NEGATIVE_ZERO:
        return Fraction(0)
    if word > MAX_WORD:
        raise ValueError("Finite nonnegative F32 required")
    exponent, mantissa = (word >> 23) & 255, word & 0x7FFFFF
    if exponent:
        mantissa |= 1 << 23
        power = exponent - 150
    else:
        power = -149
    return (Fraction(mantissa << power) if power >= 0
            else Fraction(mantissa, 1 << -power))


def coefficient(word: int) -> Fraction:
    return 2 * f32(word)


def first_word(value: Fraction) -> int | None:
    if not isinstance(value, Fraction):
        raise TypeError("Exact threshold required")
    lo, hi = 0, MAX_WORD
    if coefficient(hi) < value:
        return None
    while lo < hi:
        mid = (lo + hi) // 2
        if coefficient(mid) >= value:
            hi = mid
        else:
            lo = mid + 1
    return lo


def last_word(value: Fraction) -> int | None:
    if not isinstance(value, Fraction):
        raise TypeError("Exact threshold required")
    if value < 0:
        return None
    lo, hi = 0, MAX_WORD
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if coefficient(mid) <= value:
            lo = mid
        else:
            hi = mid - 1
    return lo


@dataclass(frozen=True)
class Row:
    identity: str
    sign: int
    fixed_score: Fraction
    fixed_absolute_mass: Fraction
    q_plus: Fraction
    q_minus: Fraction
    margin: Fraction

    def halfspace(self) -> tuple[Fraction, Fraction]:
        if not isinstance(self.identity, str) or not self.identity:
            raise ValueError("Original row identity required")
        if type(self.sign) is not int or self.sign not in (-1, 1):
            raise ValueError("Binary protection sign required")
        if not all(isinstance(v, Fraction) for v in
                   (self.fixed_score, self.fixed_absolute_mass,
                    self.q_plus, self.q_minus, self.margin)):
            raise TypeError("Exact Fractions required")
        if self.fixed_absolute_mass < abs(self.fixed_score):
            raise ValueError("Absolute mass must dominate fixed score")
        if min(self.q_plus, self.q_minus) <= 0 or self.margin < 0:
            raise ValueError("Interior pair and nonnegative margin required")
        slope = self.sign * (self.q_plus - self.q_minus)
        slope -= GAMMA * (self.q_plus + self.q_minus)
        rhs = self.margin + GAMMA * self.fixed_absolute_mass + TINY
        rhs -= self.sign * self.fixed_score
        return slope, rhs


@dataclass(frozen=True)
class Interval:
    status: str
    lower: Fraction
    upper: Fraction
    first: int | None
    last: int | None
    lower_reasons: tuple[str, ...]
    upper_reasons: tuple[str, ...]
    constant_conflicts: tuple[str, ...]
    row_count: int
    original_a: Fraction
    original_pass: bool


def protected_interval(original_half_word: int, fixed_cost: Fraction,
                       pair_rms_sum: Fraction, budget: Fraction,
                       rows: Sequence[Row], expected_row_count: int) -> Interval:
    """Conditional original numeric constraints on a=2*x >= original a.

    Caller binds original centered field, zero parent pair, RMS and protected
    rows. Actual candidate readout/enclosure and empirical quality are separate.
    """
    if type(expected_row_count) is not int or not 0 <= expected_row_count <= 4096:
        raise ValueError("Explicit bounded row count required")
    if len(rows) != expected_row_count or len({r.identity for r in rows}) != len(rows):
        raise ValueError("Row count or unique original identities differ")
    if not all(isinstance(v, Fraction) for v in (fixed_cost, pair_rms_sum, budget)):
        raise TypeError("Exact cost, RMS and budget required")
    if fixed_cost < 0 or pair_rms_sum <= 0 or budget <= 0:
        raise ValueError("Invalid cost, RMS or budget")
    a0 = coefficient(original_half_word)
    word0 = 0 if original_half_word == NEGATIVE_ZERO else original_half_word
    maximum = coefficient(MAX_WORD)
    budget_hi = (budget - fixed_cost) / pair_rms_sum
    lower, upper = a0, min(maximum, budget_hi)
    lr = ["NONDECREASING_ORIGINAL_COEFFICIENT"]
    ur = []
    if budget_hi <= maximum:
        ur.append("ORIGINAL_RMS_L1_BUDGET")
    if maximum <= budget_hi:
        ur.append("FINITE_F32_HALF")
    conflicts = []
    original_pass = fixed_cost + pair_rms_sum * a0 <= budget
    for row in rows:
        slope, rhs = row.halfspace()
        original_pass = original_pass and slope * a0 >= rhs
        reason = "PROTECTED_ROW:" + row.identity
        if slope > 0:
            threshold = rhs / slope
            if threshold > lower:
                lower, lr = threshold, [reason]
            elif threshold == lower:
                lr.append(reason)
        elif slope < 0:
            threshold = rhs / slope
            if threshold < upper:
                upper, ur = threshold, [reason]
            elif threshold == upper:
                ur.append(reason)
        elif rhs > 0:
            conflicts.append(row.identity)
    first = last = None
    if conflicts or lower > upper:
        status = "EMPTY_DECLARED_REAL_RAY"
    else:
        first, last = first_word(lower), last_word(upper)
        if first is None or last is None or first > last:
            status = "EMPTY_DECLARED_F32_GRID"
        else:
            status = "NONEMPTY_F32_RAY"
            if not (first >= word0 and lower <= coefficient(first) <= upper
                    and lower <= coefficient(last) <= upper):
                raise ArithmeticError("Stored endpoint inconsistency")
    return Interval(status, lower, upper, first, last, tuple(lr), tuple(ur),
                    tuple(conflicts), len(rows), a0, bool(original_pass))
