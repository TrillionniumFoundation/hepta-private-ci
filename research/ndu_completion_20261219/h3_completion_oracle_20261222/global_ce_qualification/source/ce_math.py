"""Decimal arithmetic and first-order duals; no model or old oracle imports."""
from decimal import Decimal, ROUND_HALF_EVEN, getcontext
from fractions import Fraction

PRECISION = 100
VALUE_TOL = Decimal("1e-70")
FD_TOL = Decimal("1e-8")
LIMIT_TOL = Decimal("1e-16")
WORK = {"exp": 0, "ln": 0, "family_direct": 0, "family_recursive": 0,
        "bellman_roots": 0, "bellman_nodes": 0, "saved_policy_moments": 0}

def dec(x):
    if isinstance(x, Decimal):
        return x
    if isinstance(x, Fraction):
        return Decimal(x.numerator) / Decimal(x.denominator)
    return Decimal(str(x))

def exp(x):
    WORK["exp"] += 1
    return dec(x).exp()

def ln(x):
    WORK["ln"] += 1
    return dec(x).ln()

def reset_work():
    for key in WORK:
        WORK[key] = 0

class Dual:
    def __init__(self, value, grad=(0, 0, 0)):
        self.v = dec(value)
        self.g = tuple(dec(x) for x in grad)

    def __add__(self, other):
        b = lift(other)
        return Dual(self.v+b.v, tuple(x+y for x, y in zip(self.g, b.g)))

    __radd__ = __add__

    def __neg__(self):
        return Dual(-self.v, tuple(-x for x in self.g))

    def __sub__(self, other):
        return self+-lift(other)

    def __rsub__(self, other):
        return lift(other)+-self

    def __mul__(self, other):
        b = lift(other)
        return Dual(self.v*b.v, tuple(x*b.v+self.v*y for x, y in zip(self.g, b.g)))

    __rmul__ = __mul__

    def __truediv__(self, other):
        b = lift(other)
        return Dual(self.v/b.v, tuple((x*b.v-self.v*y)/(b.v*b.v)
                                     for x, y in zip(self.g, b.g)))

    def __rtruediv__(self, other):
        return lift(other)/self

    def exp(self):
        y = exp(self.v)
        return Dual(y, tuple(y*x for x in self.g))

    def ln(self):
        return Dual(ln(self.v), tuple(x/self.v for x in self.g))

def lift(x):
    return x if isinstance(x, Dual) else Dual(x)

def ce_dual(rows, gamma):
    if gamma == 0:
        return sum((p*y for p, y in rows), Dual(0))
    moment = sum((p*(-gamma*y).exp() for p, y in rows), Dual(0))
    return -moment.ln()/gamma

def configure():
    getcontext().prec = PRECISION
    getcontext().rounding = ROUND_HALF_EVEN
    reset_work()
