"""Exact global value, gradient-norm and Hessian-norm upper bounds.

All norms are Euclidean in the same seven physical parameter coordinates.
The caller must provide valid child bounds on one common convex domain.
No fixed-policy selection, parameter update or numeric qualification runs here.
"""

from dataclasses import dataclass
from fractions import Fraction as F
import math


def exact(value):
    if type(value) is int or isinstance(value, F):
        return F(value)
    if type(value) is float and math.isfinite(value):
        return F.from_float(value)
    raise TypeError("expected a finite binary64, integer or Fraction")


@dataclass(frozen=True)
class Bound:
    lo: F
    hi: F
    B: F
    L: F

    def __post_init__(self):
        for name in ("lo", "hi", "B", "L"):
            object.__setattr__(self, name, exact(getattr(self, name)))
        if self.lo > self.hi or self.B < 0 or self.L < 0:
            raise ValueError("invalid range or negative derivative bound")

    @property
    def absmax(self):
        return max(abs(self.lo), abs(self.hi))

    def __add__(self, other):
        other = as_bound(other)
        return Bound(self.lo + other.lo, self.hi + other.hi,
                     self.B + other.B, self.L + other.L)

    __radd__ = __add__

    def __neg__(self):
        return Bound(-self.hi, -self.lo, self.B, self.L)

    def __sub__(self, other):
        return self + (-as_bound(other))

    def __rsub__(self, other):
        return as_bound(other) + (-self)

    def __mul__(self, other):
        other = as_bound(other)
        products = (self.lo * other.lo, self.lo * other.hi,
                    self.hi * other.lo, self.hi * other.hi)
        return Bound(min(products), max(products),
                     other.absmax * self.B + self.absmax * other.B,
                     other.absmax * self.L + self.absmax * other.L
                     + 2 * self.B * other.B)

    __rmul__ = __mul__

    def __truediv__(self, scalar):
        denominator = exact(scalar)
        if denominator == 0:
            raise ZeroDivisionError("zero scalar denominator")
        return self * (F(1) / denominator)

    def square(self):
        low = F(0) if self.lo <= 0 <= self.hi else min(self.lo**2, self.hi**2)
        return Bound(low, self.absmax**2, 2 * self.absmax * self.B,
                     2 * self.absmax * self.L + 2 * self.B**2)

    def tanh(self):
        return Bound(-1, 1, self.B, self.L + F(4, 5) * self.B**2)

    def sigmoid(self):
        return Bound(0, 1, self.B / 4, self.L / 4 + self.B**2 / 10)


def constant(value):
    value = exact(value)
    return Bound(value, value, 0, 0)


def as_bound(value):
    return value if isinstance(value, Bound) else constant(value)


def variable(center, radius):
    """One original coordinate; reuse this same coordinate throughout the DAG."""
    center, radius = exact(center), exact(radius)
    if radius < 0:
        raise ValueError("negative coordinate radius")
    return Bound(center - radius, center + radius, 1, 0)


def coefficients():
    """Six slots: (v_plus, v_minus, p, alpha, beta, c); h is constant."""
    H, A, beta_max = F(51, 100), F(31, 100), F(13, 100)
    p_upper, S, Sp, Spp = F(43, 50), F(1), F(13, 5), F(27)
    D, K, m = F(7, 2), F(4, 5), F(8419, 10000)
    r = (p_upper + H * beta_max * S,
         p_upper + H * beta_max * S,
         D * (1 + H * beta_max * Sp), H, H, H)
    ell = (F(0), F(0), F(0), H, F(0), F(0))
    T = H * A * K
    W = [[F(0) for _ in range(6)] for _ in range(6)]
    for i in (0, 1):
        for j in (0, 1):
            W[i][j] = H * beta_max * K * S**2
        W[2][i] = W[i][2] = 1 + H * beta_max * Sp * (1 + K * S * D)
        W[4][i] = W[i][4] = H * S
    W[2][2] = H * beta_max * (K * (Sp * D)**2 + Spp * D)
    W[4][2] = W[2][4] = H * Sp * D
    a = tuple(value / m for value in r)
    C = tuple(tuple((W[i][j] + ell[i] * a[j] + ell[j] * a[i]
                     + T * a[i] * a[j]) / m for j in range(6))
              for i in range(6))
    return {"m": m, "r": r, "ell": ell, "T": T,
            "W": tuple(tuple(row) for row in W), "a": a, "C": C}


def require_range(value, lo, hi, label):
    if value.lo < lo or value.hi > hi:
        raise ValueError(label + " is outside the common declared domain")


def implicit_lift(v_plus, v_minus, p, alpha, beta, c, h):
    """Bound the unique root of y=mean+h*(alpha*tanh(y)+beta*tanh(z)+c).

    z=sqrt(p*(1-p)/h)*(v_plus-v_minus). Children and all preferences may
    depend on the same seven parameters. This routine keeps every ordered
    cross-slot term; physical event probabilities are not adjoint weights.
    """
    slots = tuple(as_bound(v) for v in (v_plus, v_minus, p, alpha, beta, c))
    v_plus, v_minus, p, alpha, beta, c = slots
    h = exact(h)
    if not F(29, 100) <= h <= F(51, 100):
        raise ValueError("constant duration outside declared domain")
    require_range(v_plus, -F(5, 4), F(9, 4), "positive child")
    require_range(v_minus, -F(5, 4), F(9, 4), "negative child")
    require_range(p, F(7, 50), F(43, 50), "event probability")
    require_range(alpha, -F(31, 100), F(31, 100), "alpha")
    require_range(beta, -F(13, 100), F(13, 100), "beta")
    require_range(c, -F(1, 25), F(1, 25), "c")
    coef = coefficients()
    B = sum((coef["a"][i] * slots[i].B for i in range(6)), F(0))
    L = sum((coef["a"][i] * slots[i].L for i in range(6)), F(0))
    L += sum((coef["C"][i][j] * slots[i].B * slots[j].B
              for i in range(6) for j in range(6)), F(0))
    offset = h * (alpha.absmax + beta.absmax + c.absmax)
    lo = min(v_plus.lo, v_minus.lo) - offset
    hi = max(v_plus.hi, v_minus.hi) + offset
    return Bound(lo, hi, B, L)
