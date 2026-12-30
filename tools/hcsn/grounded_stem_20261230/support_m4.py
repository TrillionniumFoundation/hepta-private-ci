"""Finite successor support for a fixed complete critic, standard library only.

Input moments are (mean, raw second moment). Coordinates and all domain
operations are exact Fraction. A returned rectangle is a lossless summary
of TWO specific extremal risks for nonpositive support, not of the joint set.
"""
from fractions import Fraction as F
from dataclasses import dataclass

ZERO, FOUR, SIXTEEN = F(0), F(4), F(16)


class EmptySupportBox(ValueError):
    """The bounds contradict the declared finite joint support."""


def _checked(box, values):
    values = tuple(values)
    if len(box) != 4 or not values:
        raise ValueError("need a rectangle and at least one successor")
    if any(type(x) is not F for x in (*values, *box)):
        raise TypeError("only exact Fraction endpoints and values")
    if box[0] > box[1] or box[2] > box[3]:
        raise ValueError("interval order")
    return tuple(sorted(set(values)))


def chord(x, y, mu):
    return (x + y) * mu - x * y


@dataclass(frozen=True)
class Projection:
    left: F
    right: F
    s_lo_left: F
    s_hi_left: F
    s_lo_right: F
    s_hi_right: F

    def risk_points(self):
        """Requires the monotonicity domain documented in main_delta_zh.md."""
        return (self.left, self.s_hi_left), (self.right, self.s_lo_right)


def project(box, values):
    """Exact projection of conv{(x,x*x)} intersect rectangle, all signs."""
    xs = _checked(box, values)
    a, b, c, d = box
    lo, hi = max(a, xs[0]), min(b, xs[-1])
    if len(xs) == 1:
        m, s = xs[0], xs[0] ** 2
        if lo > hi or not c <= s <= d:
            raise EmptySupportBox("incompatible singleton")
        return Projection(m, m, s, s, s, s)
    # L(mu) is the maximum of adjacent secant lines. U(mu) is the outer
    # secant. L <= d and U >= c give linear constraints even across zero.
    edges = tuple(zip(xs, xs[1:]))
    constraints = [(u + v, d + u * v) for u, v in edges]
    constraints.append((-(xs[0] + xs[-1]), -c - xs[0] * xs[-1]))
    for slope, rhs in constraints:
        if slope > 0:
            hi = min(hi, rhs / slope)
        elif slope < 0:
            lo = max(lo, rhs / slope)
        elif rhs < 0:
            raise EmptySupportBox("incompatible horizontal face")
    if lo > hi:
        raise EmptySupportBox("empty finite-support intersection")

    def section(mu):
        lower = max(c, max(chord(u, v, mu) for u, v in edges))
        upper = min(d, chord(xs[0], xs[-1], mu))
        if lower > upper:
            raise ArithmeticError("bad projection")
        return lower, upper

    return Projection(lo, hi, *section(lo), *section(hi))


def m4_box(box, values):
    """Tighten a known M4 box for input to the unchanged frozen P256 core."""
    xs = _checked(box, values)
    if not -FOUR <= xs[0] <= xs[-1] <= ZERO:
        raise ValueError("outside the frozen support [-4,0]")
    if any(max(x.numerator.bit_length(), x.denominator.bit_length()) > 256
           for x in (*xs, *box)):
        raise ValueError("input outside 256-bit contract")
    p = project(box, xs)
    out = (p.left, p.right, p.s_lo_right, p.s_hi_left)
    if out[2] > out[3]:
        raise ArithmeticError("negative support must have descending boundaries")
    if any(max(x.numerator.bit_length(), x.denominator.bit_length()) > 256 for x in out):
        raise OverflowError("exact tightened endpoint exceeds P256 API input bound")
    return out
