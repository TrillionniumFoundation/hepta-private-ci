"""Outward Decimal intervals for the fixed CTMC transform proof.

This module performs no work on import.  Every arithmetic request belongs to
one Budget.  No binary floating-point value is accepted as scientific input.
"""
from contextlib import contextmanager
from decimal import (Decimal, Context, ROUND_FLOOR, ROUND_CEILING,
                     ROUND_HALF_EVEN, InvalidOperation, DivisionByZero, Overflow)
from fractions import Fraction
from math import factorial
from time import monotonic

PRECISION = 48
TRIG_ORDER = 32
LIMITS = {
    "panel": 8192, "split": 4051, "tail": 6, "jet": 16384,
    "context": 6, "setup": 1, "pi_term": 80, "coefficient": 66,
    "real_operation": 40000000, "complex_operation": 8000000,
    "transcendental": 400000, "trig_term": 20000000,
    "constant_conversion": 2000000,
}
SCIENCE_SECONDS = 180.0


class BudgetExceeded(RuntimeError):
    pass


class Budget:
    def __init__(self, seconds=SCIENCE_SECONDS):
        if seconds != SCIENCE_SECONDS:
            raise ValueError("The frozen scientific deadline cannot be changed")
        self.started = monotonic()
        self.attempts = {}
        self.events = []
        self.failures = []
        self.serial = 0
        self.low_operations = 0

    def _begin(self, kind):
        self.serial += 1
        rec = self.attempts.setdefault(
            kind, {"started": 0, "completed": 0, "failed": 0})
        rec["started"] += 1
        try:
            if kind not in LIMITS or rec["started"] > LIMITS[kind]:
                raise BudgetExceeded("request cap: " + kind)
            self.low_operations += 1
            if self.low_operations % 256 == 0:
                self.check_time()
        except BaseException as exc:
            rec["failed"] += 1
            self.failures.append({"id": self.serial, "kind": kind,
                                  "error": repr(exc), "phase": "admission"})
            raise
        return self.serial

    def check_time(self):
        if monotonic() - self.started > SCIENCE_SECONDS:
            raise BudgetExceeded("scientific wall-time cap")

    def unit(self, kind):
        self._begin(kind)
        self.attempts[kind]["completed"] += 1

    def named_operation(self, kind, fn):
        token = self._begin(kind)
        try:
            ans = fn()
        except BaseException as exc:
            self.attempts[kind]["failed"] += 1
            self.failures.append({"id": token, "kind": kind, "error": repr(exc)})
            raise
        self.attempts[kind]["completed"] += 1
        return ans

    def operation(self, fn):
        return self.named_operation("real_operation", fn)

    @contextmanager
    def request(self, kind, detail):
        event = {"kind": kind, "detail": detail, "status": "started"}
        self.events.append(event)
        begin = monotonic()
        try:
            event["id"] = self._begin(kind)
            self.check_time()
            yield event
        except BaseException as exc:
            # _begin itself accounts for an admission failure.
            if "id" in event:
                self.attempts[kind]["failed"] += 1
            event["status"] = "failed"
            event["error"] = repr(exc)
            raise
        else:
            self.attempts[kind]["completed"] += 1
            event["status"] = "completed"
        finally:
            event["elapsed_seconds"] = monotonic() - begin

    def snapshot(self):
        return {"limits": dict(LIMITS), "attempts": self.attempts,
                "events": self.events, "failures": self.failures,
                "elapsed_seconds": monotonic() - self.started}


def counted(kind):
    def decorate(fn):
        def call(self, *args, **kwargs):
            budget = self.e.b if hasattr(self, "e") else self.b
            return budget.named_operation(kind, lambda: fn(self, *args, **kwargs))
        return call
    return decorate


class Interval:
    __slots__ = ("e", "lo", "hi")

    def __init__(self, engine, lo, hi):
        if not isinstance(lo, Decimal) or not isinstance(hi, Decimal):
            raise TypeError("Internal endpoints must be exact Decimal objects")
        if not lo.is_finite() or not hi.is_finite() or lo > hi:
            raise ValueError("Invalid finite interval")
        self.e, self.lo, self.hi = engine, lo, hi

    def coerce(self, other):
        if isinstance(other, Interval):
            if other.e is not self.e:
                raise ValueError("Mixed arithmetic engines")
            return other
        return self.e.i(other)

    def __add__(self, other):
        b = self.coerce(other)
        return self.e.b.operation(lambda: Interval(
            self.e, self.e.down.add(self.lo, b.lo),
            self.e.up.add(self.hi, b.hi)))

    __radd__ = __add__

    def __neg__(self):
        return self.e.b.operation(lambda: Interval(
            self.e, self.hi.copy_negate(), self.lo.copy_negate()))

    def __sub__(self, other):
        return self + (-self.coerce(other))

    def __rsub__(self, other):
        return self.coerce(other) - self

    def __mul__(self, other):
        b = self.coerce(other)
        def run():
            pairs = [(x, y) for x in (self.lo, self.hi)
                     for y in (b.lo, b.hi)]
            return Interval(self.e,
                            min(self.e.down.multiply(x, y) for x, y in pairs),
                            max(self.e.up.multiply(x, y) for x, y in pairs))
        return self.e.b.operation(run)

    __rmul__ = __mul__

    def reciprocal(self):
        def run():
            if self.lo <= 0 <= self.hi:
                raise ValueError("Interval denominator contains zero")
            one = Decimal(1)
            return Interval(self.e, self.e.down.divide(one, self.hi),
                            self.e.up.divide(one, self.lo))
        return self.e.b.operation(run)

    def __truediv__(self, other):
        return self * self.coerce(other).reciprocal()

    def __rtruediv__(self, other):
        return self.coerce(other) / self

    def __pow__(self, n):
        if isinstance(n, bool) or not isinstance(n, int) or not 0 <= n <= 512:
            raise ValueError("Only bounded nonnegative integer powers")
        ans, v = self.e.i(1), self
        while n:
            if n & 1:
                ans = ans * v
            n //= 2
            if n:
                v = v * v
        return ans

    def square(self):
        def run():
            a = self.e.down.multiply(self.lo, self.lo)
            b = self.e.down.multiply(self.hi, self.hi)
            low = Decimal(0) if self.lo <= 0 <= self.hi else min(a, b)
            high = max(self.e.up.multiply(self.lo, self.lo),
                       self.e.up.multiply(self.hi, self.hi))
            return Interval(self.e, low, high)
        return self.e.b.operation(run)

    @counted("transcendental")
    def sqrt(self):
        def run():
            if self.lo < 0:
                raise ValueError("Negative square-root lower endpoint")
            a, b = self.e.nearest.sqrt(self.lo), self.e.nearest.sqrt(self.hi)
            low = Decimal(0) if self.lo == 0 else self.e.down.next_minus(a)
            high = Decimal(0) if self.hi == 0 else self.e.up.next_plus(b)
            return Interval(self.e, max(Decimal(0), low), high)
        return self.e.b.operation(run)

    @counted("transcendental")
    def exp(self):
        def run():
            a, b = self.e.nearest.exp(self.lo), self.e.nearest.exp(self.hi)
            return Interval(self.e, max(Decimal(0), self.e.down.next_minus(a)),
                            self.e.up.next_plus(b))
        return self.e.b.operation(run)

    def intersect(self, low, high):
        a, b = self.coerce(low), self.coerce(high)
        return self.e.b.operation(lambda: Interval(
            self.e, max(self.lo, a.lo), min(self.hi, b.hi)))

    def pair(self):
        return [str(self.lo), str(self.hi)]


class ComplexInterval:
    __slots__ = ("re", "im", "e")

    def __init__(self, real, imag):
        if real.e is not imag.e:
            raise ValueError("Mixed arithmetic engines")
        self.re, self.im, self.e = real, imag, real.e

    def coerce(self, value):
        if isinstance(value, ComplexInterval):
            if value.e is not self.e:
                raise ValueError("Mixed arithmetic engines")
            return value
        return self.e.c(value)

    @counted("complex_operation")
    def __add__(self, other):
        b = self.coerce(other)
        return ComplexInterval(self.re + b.re, self.im + b.im)

    __radd__ = __add__

    @counted("complex_operation")
    def __neg__(self):
        return ComplexInterval(-self.re, -self.im)

    def __sub__(self, other):
        return self + (-self.coerce(other))

    def __rsub__(self, other):
        return self.coerce(other) - self

    @counted("complex_operation")
    def __mul__(self, other):
        b = self.coerce(other)
        return ComplexInterval(self.re * b.re - self.im * b.im,
                               self.re * b.im + self.im * b.re)

    __rmul__ = __mul__

    @counted("complex_operation")
    def reciprocal(self):
        d = self.re.square() + self.im.square()
        if d.lo <= 0:
            raise ValueError("Complex rectangle may contain zero")
        return ComplexInterval(self.re / d, (-self.im) / d)

    def __truediv__(self, other):
        return self * self.coerce(other).reciprocal()

    def __rtruediv__(self, other):
        return self.coerce(other) / self

    def __pow__(self, n):
        if isinstance(n, bool) or not isinstance(n, int) or not 0 <= n <= 128:
            raise ValueError("Bounded integer complex power required")
        ans, v = self.e.c(1), self
        while n:
            if n & 1:
                ans = ans * v
            n //= 2
            if n:
                v = v * v
        return ans

    def abs_interval(self):
        return (self.re.square() + self.im.square()).sqrt()

    def exp(self):
        s, c = self.e.sin_cos(self.im)
        scale = self.re.exp()
        return ComplexInterval(scale * c, scale * s)

    def pair(self):
        return {"real": self.re.pair(), "imag": self.im.pair()}


class Engine:
    def __init__(self, budget):
        self.b = budget
        self.down = Context(prec=PRECISION, rounding=ROUND_FLOOR,
                            Emin=-999999, Emax=999999)
        self.up = Context(prec=PRECISION, rounding=ROUND_CEILING,
                          Emin=-999999, Emax=999999)
        self.nearest = Context(prec=PRECISION, rounding=ROUND_HALF_EVEN,
                               Emin=-999999, Emax=999999)
        for ctx in (self.down, self.up, self.nearest):
            for sig in (InvalidOperation, DivisionByZero, Overflow):
                ctx.traps[sig] = True
        self.cache = {}
        self.trig_full_range_returns = 0
        with budget.request("setup", {"precision": PRECISION,
                                      "trig_order": TRIG_ORDER}):
            self.pi = 16 * self.atan_reciprocal(5, 60) - 4 * self.atan_reciprocal(239, 20)
            self.sin_coefficients, self.cos_coefficients = [], []
            for k in range(TRIG_ORDER + 1):
                for target, power in ((self.sin_coefficients, 2*k+1),
                                      (self.cos_coefficients, 2*k)):
                    budget.unit("coefficient")
                    target.append(self.i(Fraction((-1)**k, factorial(power))))
            # Taylor orders 65 and 66 respectively; this one bound covers both.
            self.trig_remainder = self.i(Fraction(
                4**(2*TRIG_ORDER+2), factorial(2*TRIG_ORDER+2)))

    def i(self, value):
        if isinstance(value, Interval):
            if value.e is not self:
                raise ValueError("Mixed engine")
            return value
        if isinstance(value, bool) or isinstance(value, (float, complex)):
            raise TypeError("Use exact integers, decimals or rationals")
        if not isinstance(value, (int, str, Decimal, Fraction)):
            raise TypeError("Unsupported exact scalar")
        key = (type(value).__name__, str(value))
        if key in self.cache:
            return self.cache[key]
        def convert():
            if isinstance(value, Fraction):
                n, d = Decimal(value.numerator), Decimal(value.denominator)
                lo, hi = self.down.divide(n, d), self.up.divide(n, d)
            else:
                lo = hi = Decimal(value)
            ans = Interval(self, lo, hi)
            # Fixed scalars and coefficients only; computed endpoints are
            # wrapped directly instead of filling this cache.
            if len(self.cache) < 4096:
                self.cache[key] = ans
            return ans
        return self.b.named_operation("constant_conversion", convert)

    def interval(self, low, high):
        a, b = self.i(low), self.i(high)
        return Interval(self, a.lo, b.hi)

    def c(self, real=0, imag=0):
        return ComplexInterval(self.i(real), self.i(imag))

    def atan_reciprocal(self, base, terms):
        total = Fraction(0)
        for k in range(terms):
            self.b.unit("pi_term")
            total += Fraction((-1)**k, (2*k+1)*base**(2*k+1))
        next_term = Fraction((-1)**terms, (2*terms+1)*base**(2*terms+1))
        a, b = sorted((total, total + next_term))
        return self.interval(a, b)

    @counted("transcendental")
    def sin_cos(self, x):
        twopi = 2 * self.pi
        midpoint = self.nearest.divide(self.nearest.add(x.lo, x.hi), Decimal(2))
        midperiod = self.nearest.divide(
            self.nearest.add(twopi.lo, twopi.hi), Decimal(2))
        k = int(self.nearest.divide(midpoint, midperiod).to_integral_value(
            rounding=ROUND_HALF_EVEN))
        reduced = x - k * twopi
        if reduced.lo < -4 or reduced.hi > 4:
            self.trig_full_range_returns += 1
            return self.interval(-1, 1), self.interval(-1, 1)
        y = reduced.square()
        outputs = []
        for coeff in (self.sin_coefficients, self.cos_coefficients):
            p = coeff[-1]
            for c in reversed(coeff[:-1]):
                self.b.unit("trig_term")
                p = p * y + c
            outputs.append(p)
        s = outputs[0] * reduced
        c = outputs[1]
        error = Interval(self, self.trig_remainder.hi.copy_negate(),
                         self.trig_remainder.hi)
        return ((s + error).intersect(-1, 1),
                (c + error).intersect(-1, 1))
