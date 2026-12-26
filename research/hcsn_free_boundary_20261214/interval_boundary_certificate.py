"""Directed integer intervals and first-order interval AD for analytic B(ell).

Seven physical parameters are fixed. This is not an FP64 or trajectory proof.
"""
import argparse
import ast
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import time

HERE = Path(__file__).resolve().parent
MODEL_SOURCE = HERE / "numpy_contact_reference.py"
SCALE = 10**35
PARTITIONS = 128


def floor_ratio(n, d):
    if d < 0:
        n, d = -n, -d
    return n//d


def ceil_ratio(n, d):
    return -floor_ratio(-n, d)


class Interval:
    def __init__(self, low, high):
        assert low <= high
        self.lo, self.hi = int(low), int(high)

    @staticmethod
    def point(value):
        if isinstance(value, Interval):
            return value
        value = Fraction(value)
        return Interval(floor_ratio(value.numerator*SCALE, value.denominator),
                        ceil_ratio(value.numerator*SCALE, value.denominator))

    def __add__(self, other):
        other = self.point(other)
        return Interval(self.lo+other.lo, self.hi+other.hi)

    __radd__ = __add__

    def __neg__(self):
        return Interval(-self.hi, -self.lo)

    def __sub__(self, other):
        return self+-self.point(other)

    def __rsub__(self, other):
        return self.point(other)+-self

    def __mul__(self, other):
        other = self.point(other)
        products = [a*b for a in (self.lo, self.hi) for b in (other.lo, other.hi)]
        return Interval(min(products)//SCALE, ceil_ratio(max(products), SCALE))

    __rmul__ = __mul__

    def reciprocal(self):
        if self.lo <= 0 <= self.hi:
            raise ArithmeticError("interval denominator contains zero")
        return Interval(floor_ratio(SCALE*SCALE, self.hi), ceil_ratio(SCALE*SCALE, self.lo))

    def __truediv__(self, other):
        return self*self.point(other).reciprocal()

    def __rtruediv__(self, other):
        return self.point(other)*self.reciprocal()

    def sqrt(self):
        assert self.lo >= 0
        low, high = math.isqrt(self.lo*SCALE), math.isqrt(self.hi*SCALE)
        high += high*high < self.hi*SCALE
        return Interval(low, high)

    def report(self):
        return {"lower_integer": str(self.lo), "upper_integer": str(self.hi),
                "lower_display": self.lo/SCALE, "upper_display": self.hi/SCALE}


def pi_interval():
    def arctan(x):
        total = sum(((-1)**n*x**(2*n+1)/(2*n+1) for n in range(40)), Fraction(0))
        remainder = x**81/81
        low, high = Interval.point(total-remainder), Interval.point(total+remainder)
        return Interval(low.lo, high.hi)
    return 16*arctan(Fraction(1, 5))-4*arctan(Fraction(1, 239))


NORMALIZER = (2*pi_interval()).sqrt().reciprocal()


def exp_at(integer):
    if integer < 0:
        return exp_at(-integer).reciprocal()
    assert integer <= 2*SCALE
    x = Interval(integer, integer)
    term = total = Interval.point(1)
    for n in range(1, 49):
        term = term*x/n
        total = total+term
    remainder = (term*x/49)/(1-x/50)
    return Interval(total.lo, total.hi+remainder.hi)


def exponential(value):
    return Interval(exp_at(value.lo).lo, exp_at(value.hi).hi)


def cdf_at(integer):
    if integer < 0:
        return 1-cdf_at(-integer)
    assert integer <= SCALE
    x = Interval(integer, integer)
    term = integral = x
    square = x*x
    for n in range(1, 33):
        term = term*square*(2*n-1)/(2*n*(2*n+1))
        integral = integral+((-1)**n)*term
    remainder = term*square*65/(66*67)
    integral = Interval(integral.lo-remainder.hi, integral.hi+remainder.hi)
    return Fraction(1, 2)+NORMALIZER*integral


def cdf_interval(value):
    return Interval(cdf_at(value.lo).lo, cdf_at(value.hi).hi)


class Jet:
    def __init__(self, value, derivative=0):
        self.v, self.d = Interval.point(value), Interval.point(derivative)

    @staticmethod
    def wrap(value):
        return value if isinstance(value, Jet) else Jet(value)

    def __add__(self, other):
        other = self.wrap(other)
        return Jet(self.v+other.v, self.d+other.d)

    __radd__ = __add__

    def __neg__(self):
        return Jet(-self.v, -self.d)

    def __sub__(self, other):
        return self+-self.wrap(other)

    def __rsub__(self, other):
        return self.wrap(other)+-self

    def __mul__(self, other):
        other = self.wrap(other)
        return Jet(self.v*other.v, self.d*other.v+self.v*other.d)

    __rmul__ = __mul__

    def __truediv__(self, other):
        other = self.wrap(other)
        return Jet(self.v/other.v, (self.d*other.v-self.v*other.d)/(other.v*other.v))

    def __rtruediv__(self, other):
        return self.wrap(other)/self

    def sqrt(self):
        value = self.v.sqrt()
        return Jet(value, self.d/(2*value))

    def exp(self):
        value = exponential(self.v)
        return Jet(value, value*self.d)

    def cdf(self):
        density = NORMALIZER*exponential(-self.v*self.v/2)
        return Jet(cdf_interval(self.v), density*self.d)


def read_constants():
    arrays = {}
    for node in ast.parse(MODEL_SOURCE.read_text()).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            name = getattr(node.targets[0], "id", None)
            if name in ("CENTER", "LOWER", "UPPER"):
                arrays[name] = [Fraction.from_float(v) for v in ast.literal_eval(node.value.args[0])]
    assert set(arrays) == {"CENTER", "LOWER", "UPPER"}
    return arrays


def matching(center, liquidity_interval):
    r, delta, tax, coupon, principal, sigma, _, maturity = [Jet(v) for v in center]
    liquidity = Jet(liquidity_interval, 1)
    s2, rate = sigma*sigma, r+liquidity
    a = (r-delta)/s2-Fraction(1, 2)
    z, h = (a*a+2*r/s2).sqrt(), (a*a+2*rate/s2).sqrt()
    scale = sigma*maturity.sqrt()
    p, w = principal/maturity, coupon/(maturity*rate)
    discount = (-rate*maturity).exp()
    d = discount*(p-w)
    flow = coupon+(1-discount)*(p-w)
    equity_flow = (1-tax)*coupon+(1-discount)*(p-w)

    def tail(root, y, diagonal=False):
        scaled = root*scale
        phi = (-scaled*scaled/2).exp()*NORMALIZER
        lower = (-scaled).cdf()
        if diagonal:
            return ((scaled.cdf()-lower)/(2*root)
                    +scale*phi-root*scale*scale*lower)
        factor = lower*(((root-y)*(root+y)*scale*scale)/2).exp()
        return ((y*scale).cdf()-factor)/(root+y)+((-y*scale).cdf()-factor)/(root-y)

    ur, tr, uq, tq = tail(z, a), tail(z, h), tail(h, a), tail(h, h, True)
    recovery = (flow/(h-a)+d*uq+w*tq)/(s2*(1+h+a)/2+tq/maturity)
    boundary = (equity_flow/(z-a)+d*ur+(w-recovery/maturity)*tr)*2/(s2*(z+a+1))
    infinity = flow/rate
    constraints = [boundary-recovery, recovery, infinity, p-recovery/maturity,
                   w-recovery/maturity, p-recovery/maturity+(1-tax)*coupon-delta*boundary,
                   p-recovery/maturity+coupon-(liquidity+delta)*recovery]
    return boundary, recovery, infinity, 1-recovery/infinity, constraints


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    constants = read_constants()
    low, high = constants["LOWER"][6], constants["UPPER"][6]
    assert low < high
    cells = []
    for index in range(PARTITIONS):
        left, right = low+(high-low)*index/PARTITIONS, low+(high-low)*(index+1)/PARTITIONS
        left_box, right_box = Interval.point(left), Interval.point(right)
        domain = Interval(left_box.lo, right_box.hi)
        b, s, infinity, risk0, constraints = matching(constants["CENTER"], domain)
        cells.append({"index": index, "left_exact": str(left), "right_exact": str(right),
                      "boundary": b.v.report(), "boundary_derivative": b.d.report(),
                      "recovery": s.v.report(), "debt_infinity": infinity.v.report(),
                      "risk0_derivative": risk0.d.report(),
                      "constraints": [v.v.report() for v in constraints]})
    def envelope(key):
        return Interval(min(int(row[key]["lower_integer"]) for row in cells),
                        max(int(row[key]["upper_integer"]) for row in cells)).report()
    constraint_minima = [min(int(row["constraints"][i]["lower_integer"]) for row in cells) for i in range(7)]
    checks = {"positive_boundary_derivative_on_every_cell": all(int(row["boundary_derivative"]["lower_integer"]) > 0 for row in cells),
              "positive_seven_contact_constraints_on_every_cell": min(constraint_minima) > 0,
              "consecutive_exact_cover": all(cells[i]["right_exact"] == cells[i+1]["left_exact"] for i in range(PARTITIONS-1))}
    result = {"status": "certified" if all(checks.values()) else "inconclusive",
              "scope": "Analytic matching formula along the entire liquidity interval; seven other parameters fixed at exact binary64 center values. Not FP64 execution or trajectory certification.",
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "model_source_sha256": hashlib.sha256(MODEL_SOURCE.read_bytes()).hexdigest(),
              "integer_scale": str(SCALE), "partitions": PARTITIONS,
              "physical_center_exact": [str(v) for v in constants["CENTER"]],
              "liquidity_interval_exact": [str(low), str(high)],
              "checks": checks, "boundary": envelope("boundary"),
              "boundary_derivative": envelope("boundary_derivative"),
              "risk0_derivative": envelope("risk0_derivative"),
              "contact_constraint_lower_integers": [str(v) for v in constraint_minima],
              "contact_constraint_lower_displays": [v/SCALE for v in constraint_minima],
              "cells": cells, "seconds": time.perf_counter()-started,
              "transcendental_bounds": {"pi": "Machin formula, 40 alternating atan terms and exact remainder", "exp": "48 terms and geometric remainder for nonnegative argument <=2; reciprocal for negative", "cdf": "32 corrections to integral power series, alternating remainder on abs(x)<=1; exact phi derivative"}}
    args.output.write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps({k: v for k, v in result.items() if k not in ("cells", "physical_center_exact")}, indent=2))
    if result["status"] != "certified":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
