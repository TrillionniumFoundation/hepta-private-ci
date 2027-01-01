"""Directed primitives and two bounded extensions of the unchanged P256 kernel."""
from fractions import Fraction
from categorical256_ndu_interval_v1 import interval_fixed as f, elementary as e
from .contract import FLOOR

BOX = f.Interval(-9 * f.SCALE, 0)
LEAF_BOX = f.Interval(-9 * f.SCALE, 0)
GRADIENT_BOX = f.Interval(0, 8192 * f.SCALE)
LOG_TERMS = 128
INVERSE_RESERVATION = 200_000
COSH_RESERVATION = 512
_ALLOWED = frozenset(("add", "sub", "neg", "mul", "div", "scale",
    "divide_integer", "point", "rational", "square", "sqrt_bounds", "intersect"))


class Arithmetic:
    def __init__(self, work):
        self.work, self.log_two = work, None

    def call(self, name, *arguments):
        if name not in _ALLOWED:
            raise ValueError("closed primitive set required")
        if name == "sqrt_bounds":
            return self.work.atomic(name, 1, f.sqrt_bounds, arguments[0])
        self.work.take(name)
        result = getattr(f, name)(*arguments)
        self.work.check()
        return result

    def interval(self, lo, hi):
        self.work.take("interval")
        return f.Interval(lo, hi)

    def exact(self, value):
        return self.call("rational", value.numerator, value.denominator)

    def _log_reduced(self, value):
        z = self.call("div", self.call("sub", value, f.ONE),
                      self.call("add", value, f.ONE))
        if z.lo < 0 or z.hi > f.SCALE // 2:
            raise ArithmeticError("positive atanh reduction failed")
        z2 = self.call("mul", z, z)
        term, total = z, z
        for n in range(1, LOG_TERMS):
            term = self.call("mul", term, z2)
            total = self.call("add", total, self.call("divide_integer", term, 2 * n + 1))
        first = self.call("mul", term, z2)
        tail = self.call("div", self.call("divide_integer", first, 2 * LOG_TERMS + 1),
                         self.call("sub", f.ONE, z2))
        return self.interval(2 * total.lo, 2 * (total.hi + tail.hi))

    def log_probability(self, value):
        if type(value) is not Fraction or not FLOOR <= value <= 1:
            raise ValueError("exact probability within [585/2**22,1] required")
        if value == 1:
            return f.ZERO
        shift, reduced = 0, value
        while reduced < 1:
            self.work.take("range_reduction")
            reduced *= 2
            shift += 1
        if shift > 13 or reduced >= 2:
            raise ArithmeticError("bounded logarithm reduction failed")
        result = self._log_reduced(self.exact(reduced))
        if shift:
            if self.log_two is None:
                self.log_two = self._log_reduced(self.call("rational", 2))
            result = self.call("sub", result, self.call("scale", self.log_two, shift))
        return self.call("intersect", result, LEAF_BOX)

    def tanh_point(self, units):
        if not -9 * f.SCALE <= units <= 0:
            raise ValueError("negative closed-box tanh argument required")
        if units == 0:
            return f.ZERO
        c = self.work.atomic("cosh_reserved", COSH_RESERVATION, e.cosh_point, units)
        sinh = self.call("sqrt_bounds", self.call("mul",
            self.call("sub", c, f.ONE), self.call("add", c, f.ONE)))
        out = self.call("neg", self.call("div", sinh, c))
        return self.call("intersect", out, f.Interval(-f.SCALE, 0))

    def slope(self, value):
        lo, hi = self.tanh_point(value.lo), self.tanh_point(value.hi)
        t = self.interval(lo.lo, hi.hi)
        result = self.call("add", self.call("add", f.ONE, f.RHO),
                           self.call("mul", f.LAMBDA, t))
        legal = f.Interval(f.SCALE + f.RHO.lo - f.LAMBDA.hi,
                           f.SCALE + f.RHO.hi)
        return self.call("intersect", result, legal)

    def inverse(self, rhs):
        value = self.work.atomic("inverse_reserved", INVERSE_RESERVATION, e.inverse, rhs)
        return self.call("intersect", value, BOX)
