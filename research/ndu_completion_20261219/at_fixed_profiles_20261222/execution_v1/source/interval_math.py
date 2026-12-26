"""Fixed 160-bit outward dyadic intervals; no host exp/log supplies a bound."""
from dataclasses import dataclass
from fractions import Fraction
from math import factorial, isfinite

BITS = 160
SCALE = 1 << BITS
COUNTS = {}


def tick(name, amount=1):
    COUNTS[name] = COUNTS.get(name, 0) + amount


def ceil_div(n, d):
    if type(n) is not int or type(d) is not int or d <= 0:
        raise ValueError("integer_division_domain")
    return -((-n) // d)


@dataclass(frozen=True, slots=True)
class Interval:
    lo: int
    hi: int

    def __post_init__(self):
        if type(self.lo) is not int or type(self.hi) is not int or self.lo > self.hi:
            raise ValueError("invalid_interval")

    @classmethod
    def ratio(cls, n, d=1):
        tick("ratio_calls")
        if type(n) is not int or type(d) is not int or d == 0:
            raise ValueError("integer_ratio_domain")
        if d < 0:
            n, d = -n, -d
        return cls(n * SCALE // d, ceil_div(n * SCALE, d))

    @classmethod
    def fraction(cls, value):
        return cls.ratio(value.numerator, value.denominator)

    @classmethod
    def binary64(cls, value):
        if type(value) is not float or not isfinite(value):
            raise ValueError("finite_binary64_required")
        return cls.ratio(*value.as_integer_ratio())

    def __add__(self, other):
        tick("interval_add_calls")
        return Interval(self.lo + other.lo, self.hi + other.hi)

    def __neg__(self):
        tick("interval_negate_calls")
        return Interval(-self.hi, -self.lo)

    def __sub__(self, other):
        return self + (-other)

    def __mul__(self, other):
        tick("interval_multiply_calls")
        products = (self.lo * other.lo, self.lo * other.hi,
                    self.hi * other.lo, self.hi * other.hi)
        return Interval(min(products) // SCALE, ceil_div(max(products), SCALE))

    def __truediv__(self, other):
        tick("interval_divide_calls")
        if other.lo <= 0:
            raise ValueError("strict_positive_divisor_required")
        pairs = [(n * SCALE, d) for n in (self.lo, self.hi) for d in (other.lo, other.hi)]
        return Interval(min(n // d for n, d in pairs), max(ceil_div(n, d) for n, d in pairs))

    def times(self, n):
        tick("integer_scale_calls")
        if type(n) is not int:
            raise ValueError("integer_scale_required")
        a, b = self.lo * n, self.hi * n
        return Interval(min(a, b), max(a, b))

    def over(self, n):
        tick("integer_divide_calls")
        if type(n) is not int or n <= 0:
            raise ValueError("positive_integer_divisor_required")
        return Interval(self.lo // n, ceil_div(self.hi, n))

    def absolute(self):
        tick("interval_absolute_calls")
        if self.lo >= 0:
            return self
        if self.hi <= 0:
            return -self
        return Interval(0, max(-self.lo, self.hi))

    def lower(self):
        return Fraction(self.lo, SCALE)

    def upper(self):
        return Fraction(self.hi, SCALE)

    def record(self):
        return dict(lo=str(self.lo), hi=str(self.hi), denominator_power=BITS)


ZERO = Interval(0, 0)
ONE = Interval(SCALE, SCALE)
_LOG2 = None


def total(values):
    out = ZERO
    for value in values:
        out = out + value
    return out


def exp(value):
    tick("exp_interval_calls")
    if value.lo < -32 * SCALE or value.hi > 32 * SCALE:
        raise ValueError("exp_fixed_argument_domain")
    y = value.over(1 << 10)
    term = answer = ONE
    for j in range(1, 49):
        term = (term * y).over(j)
        answer = answer + term
        tick("exp_nonconstant_terms")
    tail = ceil_div(2 * SCALE, 32 ** 49 * factorial(49))
    answer = answer + Interval(-tail, tail)
    if answer.lo <= 0:
        raise ValueError("exp_positive_lower_unresolved")
    for _ in range(10):
        answer = answer * answer
        tick("exp_squarings")
    return answer


def _atanh_series(z):
    square, term, answer = z * z, z, ZERO
    for j in range(128):
        answer = answer + term.over(2 * j + 1)
        if j < 127:
            term = term * square
        tick("log_series_terms")
    # True z is in [0,1/3]; its dyadic enclosure can extend above 1/3.
    tail = ceil_div(9 * SCALE, 4 * 257 * 3 ** 257)
    return answer.times(2) + Interval(0, tail)


def _log_endpoint(n):
    global _LOG2
    tick("log_endpoint_calls")
    if _LOG2 is None:
        _LOG2 = _atanh_series(Interval.ratio(1, 3))
        tick("log2_constructions")
    power = n.bit_length() - 1 - BITS
    v = Interval.ratio(n, SCALE << power) if power >= 0 else Interval.ratio(n << (-power), SCALE)
    if v.lo < SCALE or v.hi > 2 * SCALE:
        raise ValueError("log_reduction_domain")
    return _atanh_series((v - ONE) / (v + ONE)) + _LOG2.times(power)


def log(value):
    tick("log_interval_calls")
    if value.lo <= 0:
        raise ValueError("log_positive_lower_unresolved")
    low = _log_endpoint(value.lo)
    high = low if value.lo == value.hi else _log_endpoint(value.hi)
    return Interval(low.lo, high.hi)


def ce(moment):
    tick("CE_interval_calls")
    return (-log(moment)).over(5)


def exact_record(value):
    return str(value.numerator) + "/" + str(value.denominator)

# Only the two aggregated acceptance records use this larger bounded codec.
EXACT_RECORD_MAX_BITS = 2097152
EXACT_RECORD_MAX_DIGITS = 699051  # ceil(MAX_BITS/3); 2**3 < 10.
EXACT_RECORD_MAX_BYTES = 1398104
_EXACT_RECORD_CHUNK = 256


def _bounded_decimal(value):
    if type(value) is not int or abs(value).bit_length() > EXACT_RECORD_MAX_BITS:
        raise ValueError("exact_record_integer_limit")
    negative, number = value < 0, abs(value)

    def digits(n, width):
        if width <= _EXACT_RECORD_CHUNK:
            return str(n).rjust(width, "0")
        right = width // 2
        quotient, remainder = divmod(n, 10 ** right)
        return digits(quotient, width - right) + digits(remainder, right)

    width = max(1, (number.bit_length() + 2) // 3)
    text = digits(number, width).lstrip("0") or "0"
    return ("-" if negative else "") + text


def bounded_exact_record(value):
    """The existing decimal n/d value format, with explicit integer/output caps."""
    if type(value) is not Fraction or value.denominator <= 0:
        raise ValueError("exact_record_fraction_domain")
    text = _bounded_decimal(value.numerator) + "/" + _bounded_decimal(value.denominator)
    if len(text) > EXACT_RECORD_MAX_BYTES:
        raise ValueError("exact_record_size_limit")
    return text


def _bounded_decimal_read(text, signed):
    negative = text.startswith("-")
    digits = text[1:] if negative else text
    if (not digits or len(digits) > EXACT_RECORD_MAX_DIGITS or
            (negative and not signed) or any(c < "0" or c > "9" for c in digits) or
            (len(digits) > 1 and digits[0] == "0") or (negative and digits == "0")):
        raise ValueError("exact_record_decimal_syntax")

    def parse(s):
        if len(s) <= _EXACT_RECORD_CHUNK:
            return int(s)
        middle = len(s) // 2
        return parse(s[:middle]) * 10 ** (len(s) - middle) + parse(s[middle:])

    value = parse(digits)
    if value.bit_length() > EXACT_RECORD_MAX_BITS:
        raise ValueError("exact_record_integer_limit")
    return -value if negative else value


def read_bounded_exact_record(text):
    """Read bounded canonical decimal n/d without a global int-limit change."""
    if type(text) is not str or len(text) > EXACT_RECORD_MAX_BYTES or text.count("/") != 1:
        raise ValueError("exact_record_size_or_shape")
    numerator, denominator = text.split("/", 1)
    n = _bounded_decimal_read(numerator, True)
    d = _bounded_decimal_read(denominator, False)
    if d <= 0:
        raise ValueError("exact_record_denominator")
    return Fraction(n, d)
