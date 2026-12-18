"""Fixed-precision outward Decimal intervals for the bounded partition candidate.

The enclosure contract relies on Python/libmpdec's correctly rounded Decimal
exp/ln/sqrt and directed basic arithmetic. It does not prove that implementation.
No float, actor, sampler, RNG, external data, adaptive precision or adaptive
Taylor degree is used. Caller default contexts are never used for arithmetic.
"""
from dataclasses import dataclass
from decimal import (Decimal, Context, localcontext, ROUND_FLOOR, ROUND_CEILING,
                     ROUND_HALF_EVEN, InvalidOperation, DivisionByZero, Overflow,
                     Underflow, Subnormal, Inexact, Rounded, Clamped)
from fractions import Fraction
from functools import lru_cache

PRECISION = 80
DEGREE_BANDS = ((1, 24), (4, 64), (8, 128), (10, 192))
MACHIN_TERMS = (64, 20)
RATIONAL_BIT_CAP = 65536
CONTEXT = Context(prec=PRECISION, rounding=ROUND_HALF_EVEN,
                  Emin=-9999, Emax=9999, capitals=1, clamp=0)
for _signal in (InvalidOperation, DivisionByZero, Overflow):
    CONTEXT.traps[_signal] = True
for _signal in (Underflow, Subnormal, Inexact, Rounded, Clamped):
    CONTEXT.traps[_signal] = False
ZERO, ONE, HALF = Decimal(0), Decimal(1), Decimal("0.5")


def _decimal(value):
    if type(value) is not Decimal or not value.is_finite():
        raise TypeError("finite Decimal endpoint required")
    sign, digits, exponent = value.as_tuple()
    if len(digits) > 4096 or abs(exponent) > 20000:
        raise ValueError("Decimal endpoint outside bounded representation domain")
    return value


def _exact(value):
    if type(value) is Fraction:
        result = value
    elif type(value) is int:
        result = Fraction(value)
    elif type(value) is Decimal:
        result = Fraction(_decimal(value))
    elif type(value) is str:
        if not value.isascii() or not 0 < len(value) <= 4096:
            raise ValueError("bounded ASCII exact scalar string required")
        if "/" in value:
            result = Fraction(value)
        else:
            result = Fraction(_decimal(Decimal(value)))
    else:
        raise TypeError("only int, Fraction, Decimal or exact string scalars; no float/bool")
    if max(abs(result.numerator).bit_length(), result.denominator.bit_length()) > RATIONAL_BIT_CAP:
        raise ValueError("exact scalar numerator/denominator bit budget")
    return result


def _fraction_endpoints(value):
    with localcontext(CONTEXT) as ctx:
        a, b = Decimal(value.numerator), Decimal(value.denominator)
        ctx.rounding = ROUND_FLOOR
        lower = ctx.divide(a, b)
        ctx.rounding = ROUND_CEILING
        upper = ctx.divide(a, b)
    return lower, upper


@dataclass(frozen=True)
class Interval:
    lo: Decimal
    hi: Decimal

    def __post_init__(self):
        lower, upper = _decimal(self.lo), _decimal(self.hi)
        if lower > upper:
            raise ValueError("reversed interval")
        with localcontext(CONTEXT) as ctx:
            ctx.rounding = ROUND_FLOOR
            lower = ctx.create_decimal(lower)
            ctx.rounding = ROUND_CEILING
            upper = ctx.create_decimal(upper)
        if not lower.is_finite() or not upper.is_finite() or lower > upper:
            raise ArithmeticError("finite outward interval invariant")
        object.__setattr__(self, "lo", lower)
        object.__setattr__(self, "hi", upper)

    def __neg__(self):
        # Decimal unary minus otherwise consults the caller's current context.
        return Interval(self.hi.copy_negate(), self.lo.copy_negate())

    def __add__(self, other):
        other = scalar(other)
        with localcontext(CONTEXT) as ctx:
            ctx.rounding = ROUND_FLOOR
            lower = ctx.add(self.lo, other.lo)
            ctx.rounding = ROUND_CEILING
            upper = ctx.add(self.hi, other.hi)
        return Interval(lower, upper)

    def __sub__(self, other):
        other = scalar(other)
        with localcontext(CONTEXT) as ctx:
            ctx.rounding = ROUND_FLOOR
            lower = ctx.subtract(self.lo, other.hi)
            ctx.rounding = ROUND_CEILING
            upper = ctx.subtract(self.hi, other.lo)
        return Interval(lower, upper)

    def __mul__(self, other):
        other = scalar(other)
        with localcontext(CONTEXT) as ctx:
            ctx.rounding = ROUND_FLOOR
            lower = min(ctx.multiply(a, b) for a in (self.lo, self.hi) for b in (other.lo, other.hi))
            ctx.rounding = ROUND_CEILING
            upper = max(ctx.multiply(a, b) for a in (self.lo, self.hi) for b in (other.lo, other.hi))
        return Interval(lower, upper)

    def __truediv__(self, other):
        other = scalar(other)
        if other.lo <= ZERO <= other.hi:
            raise ZeroDivisionError("interval divisor contains zero")
        with localcontext(CONTEXT) as ctx:
            ctx.rounding = ROUND_FLOOR
            lower = min(ctx.divide(a, b) for a in (self.lo, self.hi) for b in (other.lo, other.hi))
            ctx.rounding = ROUND_CEILING
            upper = max(ctx.divide(a, b) for a in (self.lo, self.hi) for b in (other.lo, other.hi))
        return Interval(lower, upper)

    def __radd__(self, other):
        return scalar(other) + self

    def __rsub__(self, other):
        return scalar(other) - self

    def __rmul__(self, other):
        return scalar(other) * self

    def __rtruediv__(self, other):
        return scalar(other) / self

    def as_strings(self):
        return [str(self.lo), str(self.hi)]


def scalar(value):
    """An exact scalar outward-converted to precision 80; an Interval is unchanged."""
    if type(value) is Interval:
        return value
    return Interval(*_fraction_endpoints(_exact(value)))


def from_bounds(lower, upper):
    """Exact scalar bounds, checked before rounding. Interval arguments are rejected."""
    lower, upper = _exact(lower), _exact(upper)
    if lower > upper:
        raise ValueError("reversed exact bounds")
    return Interval(_fraction_endpoints(lower)[0], _fraction_endpoints(upper)[1])


def intersect(first, second):
    """Intersection is valid only when both operands are justified enclosures."""
    first, second = scalar(first), scalar(second)
    lower, upper = max(first.lo, second.lo), min(first.hi, second.hi)
    if lower > upper:
        raise ArithmeticError("empty interval intersection")
    return Interval(lower, upper)


def _transcendental_endpoint(value, operation, lower):
    if operation == "exp" and value == ZERO:
        return ONE
    if operation == "ln" and value == ONE:
        return ZERO
    if operation == "sqrt" and value == ZERO:
        return ZERO
    with localcontext(CONTEXT) as ctx:
        ctx.rounding = ROUND_HALF_EVEN
        rounded = getattr(ctx, operation)(value)
        if not rounded.is_finite():
            raise ArithmeticError("nonfinite Decimal transcendental result")
        result = ctx.next_minus(rounded) if lower else ctx.next_plus(rounded)
    if operation in ("exp", "sqrt") and lower:
        result = max(ZERO, result)
    if not result.is_finite():
        raise ArithmeticError("nonfinite transcendental enclosure endpoint")
    return result


def exp(value):
    value = scalar(value)
    return Interval(_transcendental_endpoint(value.lo, "exp", True),
                    _transcendental_endpoint(value.hi, "exp", False))


def ln(value):
    value = scalar(value)
    if value.lo <= ZERO:
        raise ValueError("logarithm interval must be strictly positive")
    return Interval(_transcendental_endpoint(value.lo, "ln", True),
                    _transcendental_endpoint(value.hi, "ln", False))


def sqrt(value):
    value = scalar(value)
    if value.lo < ZERO:
        raise ValueError("square-root interval must be nonnegative")
    return Interval(_transcendental_endpoint(value.lo, "sqrt", True),
                    _transcendental_endpoint(value.hi, "sqrt", False))


def _atan_reciprocal(denominator, terms):
    x = Fraction(1, denominator)
    power, total, square = x, Fraction(0), x * x
    for k in range(terms):
        term = power / (2 * k + 1)
        total += term if k % 2 == 0 else -term
        power *= square
    omitted = power / (2 * terms + 1)
    return (total, total + omitted) if terms % 2 == 0 else (total - omitted, total)


@lru_cache(maxsize=1)
def pi_fraction_bounds():
    """Machin identity; two decreasing exact alternating-series enclosures."""
    first = _atan_reciprocal(5, MACHIN_TERMS[0])
    second = _atan_reciprocal(239, MACHIN_TERMS[1])
    bounds = 16 * first[0] - 4 * second[1], 16 * first[1] - 4 * second[0]
    if not Fraction(3) < bounds[0] < bounds[1] < Fraction(22, 7):
        raise ArithmeticError("Machin positivity/range invariant")
    return bounds


@lru_cache(maxsize=1)
def pi_interval():
    return from_bounds(*pi_fraction_bounds())


@lru_cache(maxsize=1)
def _normalizer():
    return scalar(1) / sqrt(2 * pi_interval())


@lru_cache(maxsize=1)
def _mills10():
    return _normalizer() * exp(-50) / 10


def _next_term(ctx, lower, upper, square_lower, square_upper, k):
    numerator, denominator = Decimal(2 * k + 1), Decimal(2 * (k + 1) * (2 * k + 3))
    ctx.rounding = ROUND_FLOOR
    lower = ctx.divide(ctx.multiply(ctx.multiply(lower, square_lower), numerator), denominator)
    ctx.rounding = ROUND_CEILING
    upper = ctx.divide(ctx.multiply(ctx.multiply(upper, square_upper), numerator), denominator)
    return lower, upper


def _cdf_nonnegative_point(x):
    if x == ZERO:
        return Interval(HALF, HALF), {"branch": "zero", "degree": None,
                "summed_terms": 0, "remainder_upper": "0"}
    if x > Decimal(10):
        tail = _mills10()
        result = Interval((1 - tail).lo, ONE)
        return intersect(result, from_bounds(0, 1)), {"branch": "mills10", "degree": None,
                "summed_terms": 0, "remainder_upper": str(tail.hi)}
    degree = next(n for limit, n in DEGREE_BANDS if x <= Decimal(limit))
    with localcontext(CONTEXT) as ctx:
        ctx.rounding = ROUND_FLOOR
        square_lower = ctx.multiply(x, x)
        ctx.rounding = ROUND_CEILING
        square_upper = ctx.multiply(x, x)
        term_lower = term_upper = x
        total_lower = total_upper = ZERO
        for k in range(degree + 1):
            ctx.rounding = ROUND_FLOOR
            total_lower = (ctx.add(total_lower, term_lower) if k % 2 == 0
                           else ctx.subtract(total_lower, term_upper))
            ctx.rounding = ROUND_CEILING
            total_upper = (ctx.add(total_upper, term_upper) if k % 2 == 0
                           else ctx.subtract(total_upper, term_lower))
            term_lower, term_upper = _next_term(ctx, term_lower, term_upper,
                                                square_lower, square_upper, k)
        # The k=degree+1 positive term bounds the signed integral remainder.
        # Lagrange's e^(-xi) is in (0,1]; early term monotonicity is unnecessary.
        if degree % 2 == 0:
            ctx.rounding = ROUND_FLOOR
            integral_lower, integral_upper = ctx.subtract(total_lower, term_upper), total_upper
        else:
            ctx.rounding = ROUND_CEILING
            integral_lower, integral_upper = total_lower, ctx.add(total_upper, term_upper)
        ctx.rounding = ROUND_CEILING
        remainder_upper = ctx.multiply(_normalizer().hi, term_upper)
    result = scalar(Fraction(1, 2)) + _normalizer() * Interval(integral_lower, integral_upper)
    return intersect(result, from_bounds(0, 1)), {
        "branch": "series", "degree": degree, "summed_terms": degree + 1,
        "remainder_upper": str(remainder_upper)}


def _cdf_point(x):
    if x >= ZERO:
        return _cdf_nonnegative_point(x)
    result, detail = _cdf_nonnegative_point(x.copy_negate())
    detail = dict(detail)
    detail["branch"] = "symmetry_" + detail["branch"]
    return 1 - result, detail


def normal_cdf_details(value):
    """Monotone endpoint enclosure, with compact JSON-only truncation metadata.

    remainder_upper describes the analytic Taylor remainder (or Mills tail),
    not total rounding width. All arithmetic rounding is in the returned box.
    The immutable numerical module and its internal context must remain intact.
    """
    value = scalar(value)
    lower, first = _cdf_point(value.lo)
    if value.lo == value.hi:
        return lower, {"endpoints": [first]}
    upper, second = _cdf_point(value.hi)
    return Interval(lower.lo, upper.hi), {"endpoints": [first, second]}


def normal_cdf(value):
    return normal_cdf_details(value)[0]
