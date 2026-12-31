"""Outward dyadic intervals: exact integers, fixed precision, explicit work limits."""
from math import isqrt
from time import monotonic

PRECISION = 160
SCALE = 1 << PRECISION
MAX_OPERATIONS = 2000000
MAX_INTEGER_BITS = 4096

def ceil_div(numerator, denominator):
    if denominator <= 0:
        raise ValueError("positive integer denominator required")
    return -((-numerator) // denominator)

class Work:
    def __init__(self, seconds=120):
        self.counts = {}
        self.total = 0
        self.max_bits = 0
        self.started = monotonic()
        self.deadline = self.started + seconds

    def hit(self, kind, *integers):
        self.total += 1
        self.counts[kind] = self.counts.get(kind, 0) + 1
        if self.total > MAX_OPERATIONS:
            raise RuntimeError("interval operation limit")
        if integers:
            self.max_bits = max(self.max_bits, *(abs(x).bit_length() for x in integers))
        if self.max_bits > MAX_INTEGER_BITS:
            raise RuntimeError("interval integer bit limit")
        if monotonic() > self.deadline:
            raise RuntimeError("interval work deadline")

    def report(self):
        return {"operation_calls": self.total, "by_kind": dict(self.counts),
                "max_integer_bits": self.max_bits, "elapsed_seconds": monotonic()-self.started}

class Interval:
    __slots__ = ("lo", "hi", "work")

    def __init__(self, lo, hi, work):
        if type(lo) is not int or type(hi) is not int or lo > hi:
            raise ValueError("ordered integer interval required")
        work.hit("construct", lo, hi)
        self.lo, self.hi, self.work = lo, hi, work

    @classmethod
    def ratio(cls, numerator, denominator, work):
        if type(numerator) is not int or type(denominator) is not int or denominator <= 0:
            raise ValueError("integer ratio required")
        scaled = numerator*SCALE
        work.hit("ratio", scaled, denominator)
        return cls(scaled//denominator, ceil_div(scaled, denominator), work)

    @classmethod
    def binary64(cls, value, work):
        if type(value) not in (int, float):
            raise ValueError("numeric input required")
        numerator, denominator = value.as_integer_ratio()
        work.hit("binary64_input", numerator, denominator)
        out = cls.ratio(numerator, denominator, work)
        if out.lo != out.hi:
            raise ValueError("input dyadic exceeds fixed exact input precision")
        return out

    def coerce(self, value):
        if isinstance(value, Interval):
            if value.work is not self.work:
                raise ValueError("mixed work contexts")
            return value
        if type(value) is int:
            return Interval(value*SCALE, value*SCALE, self.work)
        raise TypeError("only intervals and exact integers are operands")

    def __add__(self, other):
        other = self.coerce(other)
        self.work.hit("add", self.lo+other.lo, self.hi+other.hi)
        return Interval(self.lo+other.lo, self.hi+other.hi, self.work)

    __radd__ = __add__

    def __neg__(self):
        self.work.hit("neg", self.lo, self.hi)
        return Interval(-self.hi, -self.lo, self.work)

    def __sub__(self, other):
        return self + (-self.coerce(other))

    def __rsub__(self, other):
        return self.coerce(other) - self

    def __mul__(self, other):
        other = self.coerce(other)
        products = (self.lo*other.lo, self.lo*other.hi,
                    self.hi*other.lo, self.hi*other.hi)
        self.work.hit("mul", *products)
        return Interval(min(products)//SCALE, ceil_div(max(products), SCALE), self.work)

    __rmul__ = __mul__

    def __truediv__(self, other):
        other = self.coerce(other)
        if other.lo <= 0 <= other.hi:
            raise ValueError("division interval includes zero")
        lows, highs = [], []
        for numerator in (self.lo*SCALE, self.hi*SCALE):
            for denominator in (other.lo, other.hi):
                if denominator < 0:
                    n, d = -numerator, -denominator
                else:
                    n, d = numerator, denominator
                self.work.hit("div_corner", n, d)
                lows.append(n//d)
                highs.append(ceil_div(n, d))
        return Interval(min(lows), max(highs), self.work)

    def __rtruediv__(self, other):
        return self.coerce(other)/self

    def square(self):
        products = (self.lo*self.lo, self.hi*self.hi)
        self.work.hit("square", *products)
        low = 0 if self.lo <= 0 <= self.hi else min(products)//SCALE
        return Interval(low, ceil_div(max(products), SCALE), self.work)

    def sqrt(self):
        if self.lo < 0:
            raise ValueError("negative square-root interval")
        low, high = self.lo*SCALE, self.hi*SCALE
        self.work.hit("sqrt", low, high)
        left, right = isqrt(low), isqrt(high)
        if right*right != high:
            right += 1
        return Interval(left, right, self.work)

    def intersect(self, low=None, high=None):
        lo = self.lo if low is None else max(self.lo, low)
        hi = self.hi if high is None else min(self.hi, high)
        return Interval(lo, hi, self.work)

    def abs_upper(self):
        return max(abs(self.lo), abs(self.hi))

    def wire(self):
        return {"lower_integer": str(self.lo), "upper_integer": str(self.hi),
                "denominator_power_of_two": PRECISION}

def maximum(values):
    values = list(values)
    if not values or any(v.work is not values[0].work for v in values):
        raise ValueError("nonempty same-context maximum required")
    return Interval(max(v.lo for v in values), max(v.hi for v in values), values[0].work)

def minimum(values):
    values = list(values)
    if not values or any(v.work is not values[0].work for v in values):
        raise ValueError("nonempty same-context minimum required")
    return Interval(min(v.lo for v in values), min(v.hi for v in values), values[0].work)
