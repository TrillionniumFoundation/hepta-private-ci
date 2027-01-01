"""Independent fixed-series h and finite bisection; no candidate elementary calls."""
from fractions import Fraction
from .grid import SCALE, Grid, Interval512, ceiling
from .guard import integer

MAX_STEPS = 128


class Implicit:
    def __init__(self, meter, parameters):
        self.meter, self.a = meter, Grid(meter)
        self.one = self.a.point(SCALE)
        self.rho = self.a.exact(parameters["rho"])
        self.lam = self.a.exact(parameters["lambda"])
        self.beta = self.a.exact(parameters["beta"])
        self.slope_lower = SCALE + self.rho.lo - self.lam.hi
        if self.rho.lo <= self.lam.hi or self.lam.lo < 0:
            raise ValueError("fixed monotone unit h parameters")

    def h(self, units):
        with self.meter.block("h_point", 1536):
            self.meter.tick("h_domain_and_tail", 32)
            self.meter.trace["h_calls"] = self.meter.trace.get("h_calls", 0) + 1
            integer(units, 514)
            if not -2 * SCALE <= units <= 0:
                raise ValueError("independent h domain [-2,0]")
            if units == 0:
                result = self.a.point(0)
            else:
                x = self.a.point(units)
                x2 = self.a.square(x)
                term, total = self.one, self.one
                for n in range(1, 65):
                    term = self.a.divide_integer(self.a.mul(term, x2), (2 * n - 1) * 2 * n)
                    total = self.a.add(total, term)
                    self.meter.tick("series_record")
                    self.meter.trace["partial"]["cosh"] = (n, total.lo, total.hi)
                c = Interval512(total.lo, total.hi + (1 << (512 - 359)))
                if not SCALE <= c.lo <= c.hi < 4 * SCALE:
                    raise ArithmeticError("fixed cosh range proof gate")
                z = self.a.divide(self.a.sub(c, self.one), self.a.add(c, self.one))
                if not 0 <= z.lo <= z.hi <= 3 * SCALE // 5:
                    raise ArithmeticError("fixed atanh range proof gate")
                z2 = self.a.square(z)
                term, total = z, z
                for n in range(1, 256):
                    term = self.a.mul(term, z2)
                    total = self.a.add(total, self.a.divide_integer(term, 2 * n + 1))
                    self.meter.tick("series_record")
                    self.meter.trace["partial"]["atanh"] = (n, total.lo, total.hi)
                logarithm = Interval512(2 * total.lo, 2 * total.hi + (1 << (512 - 373)))
                result = self.a.add(self.a.mul(self.a.add(self.one, self.rho), x),
                                    self.a.mul(self.lam, logarithm))
            self.meter.trace["partial"]["h_return"] = (units, result.lo, result.hi)
            return result

    def endpoint(self, target, slot):
        self.meter.tick("root_endpoint_entry", 8)
        if type(target) is not int or not -3 * SCALE // 2 <= target <= 0:
            raise ValueError("proved target subdomain [-3/2,0]")
        self.meter.trace["root_endpoint_calls"] = self.meter.trace.get("root_endpoint_calls", 0) + 1
        if target == 0:
            slot.update(iterations=0, bracket=(0, 0), local_returned=True)
            self.meter.work.check()
            slot["completed"] = True
            return Interval512(0, 0)
        lo, hi = -2 * SCALE, 0
        # h(-2) <= -2(1+rho-lambda) < -2 and h(0)=0 analytically:
        # no uncounted endpoint or domain h evaluation occurs here.
        for step in range(MAX_STEPS):
            self.meter.tick("root_iteration_control", 8)
            midpoint = (lo + hi) // 2
            value = self.h(midpoint)
            slot.update(iterations=step + 1, h_mid=(midpoint, value.lo, value.hi))
            if value.hi < target:
                lo = midpoint
            elif value.lo > target:
                hi = midpoint
            else:
                lower_num = integer((target - value.hi) * SCALE, 1032)
                upper_num = integer((target - value.lo) * SCALE, 1032)
                lo = max(lo, midpoint + lower_num // self.slope_lower)
                hi = min(hi, midpoint + ceiling(upper_num, self.slope_lower))
                if lo > hi:
                    raise ArithmeticError("independent ambiguous-root enclosure empty")
                slot["bracket"] = (lo, hi)
                break
            slot["bracket"] = (lo, hi)
        result = Interval512(lo, hi)
        slot.update(local_returned=True, bracket=(result.lo, result.hi))
        self.meter.work.check()
        slot["completed"] = True
        return result

    def inverse(self, rhs, record):
        self.meter.tick("inverse_domain", 16)
        if not -3 * SCALE // 2 <= rhs.lo <= rhs.hi <= 0:
            raise ValueError("entire independent rhs outside analytic image subdomain")
        record["endpoints"] = ({}, {})
        lower = self.endpoint(rhs.lo, record["endpoints"][0])
        upper = self.endpoint(rhs.hi, record["endpoints"][1])
        result = Interval512(lower.lo, upper.hi)
        record["raw_inverse_units"] = (result.lo, result.hi)
        return result

    def phi(self, units, positive):
        self.meter.tick("binary_phi_entry", 8)
        if len(units) != 2 or any(not -2 * SCALE <= x <= 0 for x in units):
            raise ValueError("independent binary child domain")
        p = self.a.exact(positive)
        negative = self.a.exact(Fraction(1) - positive)
        x, y = (self.a.point(value) for value in units)
        mean = self.a.add(self.a.mul(negative, x), self.a.mul(p, y))
        variance = self.a.mul(self.a.mul(negative, p), self.a.square(self.a.sub(y, x)))
        risk = self.a.mul(self.beta, self.a.sub(self.a.sqrt(self.a.add(self.one, variance)), self.one))
        result = self.a.sub(mean, risk)
        return self.a.intersect(result, min(units), max(units))
