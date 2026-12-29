"""Bounded Fraction outward arithmetic. No binary64/libm decisions."""
from dataclasses import dataclass
from fractions import Fraction as Q
import time

BITS = 96
SCALE = 1 << BITS
ORDER = 64
INTEGER_BITS = 16384
LIMITS = {"exp_requests": 8192, "exp_points": 16384, "series_advances": 1048576,
          "log_requests": 128, "log_points": 256, "log_series_advances": 32768,
          "outward_rounds": 2000000, "support_scans": 12000,
          "problem_calls": 32, "contraction_updates": 1024,
          "retained_atom_terms": 180, "coordinate_squared_terms": 384000}


class Invalid(ValueError):
    pass


class ResourceLimit(RuntimeError):
    pass


@dataclass(frozen=True)
class Interval:
    lower: Q
    upper: Q

    def __post_init__(self):
        if type(self.lower) is not Q or type(self.upper) is not Q or self.lower > self.upper:
            raise Invalid("Ordered exact Fraction endpoints are required")


class Work:
    def __init__(self, *, deadline, emit, limits=None):
        self.deadline = deadline
        self.emit = emit
        self.counts = {k: 0 for k in LIMITS}
        self.limits = dict(LIMITS if limits is None else limits)
        if set(self.limits) != set(LIMITS):
            raise Invalid("Complete named work limits are required")

    def tick(self, key, n=1):
        if key not in self.counts or type(n) is not int or n < 0:
            raise Invalid("Unknown work counter")
        self.counts[key] += n
        if self.counts[key] > self.limits[key]:
            raise ResourceLimit("Declared work limit exceeded: " + key)
        if time.monotonic() > self.deadline:
            raise ResourceLimit("Cooperative deadline exceeded")

    def checked(self, x):
        if type(x) is not Q:
            raise Invalid("Only Fraction arithmetic inputs")
        if max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > INTEGER_BITS:
            raise ResourceLimit("Exact arithmetic integer bit limit")
        return x


class Engine:
    def __init__(self, work):
        self.work = work
        self.exp_cache = {}
        self.log_cache = {}
        self._log_two = None

    def outward(self, lower, upper):
        self.work.tick("outward_rounds")
        self.work.checked(lower); self.work.checked(upper)
        if lower > upper:
            raise Invalid("Reversed interval")
        a, b = lower*SCALE, upper*SCALE
        return Interval(Q(a.numerator//a.denominator, SCALE),
                        Q(-((-b.numerator)//b.denominator), SCALE))

    def exp(self, z):
        self.work.tick("exp_requests")
        self.work.checked(z)
        if abs(z) > 8:
            raise Invalid("The fixed exponential domain is [-8,8]")
        enclosed = self.outward(z, z)
        a = self._exp_point(enclosed.lower)
        b = a if enclosed.upper == enclosed.lower else self._exp_point(enclosed.upper)
        result = Interval(a.lower, b.upper)
        self.work.emit("exp_return", input=z, result=result, counts=dict(self.work.counts))
        return result

    def _exp_point(self, z):
        if z in self.exp_cache:
            return self.exp_cache[z]
        self.work.tick("exp_points")
        if z == 0:
            result = Interval(Q(1), Q(1))
        else:
            y = abs(z)
            lo = hi = total_lo = total_hi = Q(1)
            for n in range(1, ORDER+1):
                self.work.tick("series_advances")
                term = self.outward(lo*y/n, hi*y/n)
                lo, hi = term.lower, term.upper
                total_lo += lo; total_hi += hi
                self.work.checked(total_lo); self.work.checked(total_hi)
            ratio = y/Q(ORDER+2)
            if ratio >= 1:
                raise Invalid("Taylor remainder ratio")
            tail_upper = hi*y/Q(ORDER+1)/(1-ratio)
            lower, upper = total_lo, total_hi+tail_upper
            if z < 0:
                lower, upper = 1/upper, 1/lower
            result = self.outward(lower, upper)
        self.exp_cache[z] = result
        return result

    def _unit_log(self, r):
        if not Q(1) <= r <= Q(2):
            raise Invalid("Range-reduced logarithm domain")
        if r == 1:
            return Interval(Q(0), Q(0))
        y = (r-1)/(r+1)
        q = y*y
        power = self.outward(y, y)
        lo = hi = Q(0)
        for n in range(ORDER):
            self.work.tick("log_series_advances")
            term = self.outward(power.lower/Q(2*n+1), power.upper/Q(2*n+1))
            lo += term.lower; hi += term.upper
            if n != ORDER-1:
                power = self.outward(power.lower*q, power.upper*q)
        tail = 2*power.upper*q/Q(2*ORDER+1)/(1-q)
        return self.outward(2*lo, 2*hi+tail)

    def _log_point(self, x):
        if x in self.log_cache:
            return self.log_cache[x]
        self.work.tick("log_points")
        if not Q(1,65536) <= x <= Q(65536):
            raise Invalid("The declared positive logarithm domain")
        r, k = x, 0
        while r < 1:
            r *= 2; k -= 1
        while r >= 2:
            r /= 2; k += 1
        unit = self._unit_log(r)
        if self._log_two is None:
            self._log_two = self._unit_log(Q(2))
        a, b = k*self._log_two.lower, k*self._log_two.upper
        result = self.outward(unit.lower+min(a,b), unit.upper+max(a,b))
        self.log_cache[x] = result
        return result

    def log(self, value):
        self.work.tick("log_requests")
        if type(value) is not Interval or value.lower <= 0:
            raise Invalid("A strictly positive logarithm interval is required")
        enclosed = self.outward(value.lower, value.upper)
        if enclosed.lower <= 0:
            raise Invalid("Outward projection reaches the logarithm singularity")
        a = self._log_point(enclosed.lower)
        b = a if enclosed.upper == enclosed.lower else self._log_point(enclosed.upper)
        result = Interval(a.lower, b.upper)
        self.work.emit("log_return", input=value, result=result, counts=dict(self.work.counts))
        return result
