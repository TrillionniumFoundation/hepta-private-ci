"""Exact rational local VJP; independent of HIA integer emitter and native code."""

from fractions import Fraction as F
import math

S, Q = 1 << 24, 1 << 16


def nearest(value):
    return math.floor(value + F(1, 2))


def reference(row, ticks, parameters):
    zx, zy, ax, ay = (F(value, scale) for value, scale in zip(row, (S, S, Q, Q), strict=True))
    delta, lam, omega = F(ticks, 256), F(parameters[0], 256), F(parameters[1], 256)
    a, b = 1 + delta*lam, delta*omega
    determinant = a*a + b*b
    pulled = ((a*ax + b*ay)/determinant, (a*ay - b*ax)/determinant)
    ideal = (*pulled, -delta*(pulled[0]*zx + pulled[1]*zy),
             delta*(pulled[1]*zx - pulled[0]*zy), delta*pulled[0], delta*pulled[1])
    bx, by = (F(nearest(value*Q), Q) for value in pulled)
    staged = (bx, by, -delta*(bx*zx + by*zy), delta*(by*zx - bx*zy), delta*bx, delta*by)
    return [nearest(value*Q) for value in staged], ideal


def local_bounds(row, ticks):
    delta = F(ticks, 256)
    parameter = delta*(abs(F(row[0], S)) + abs(F(row[1], S)))/(2*Q) + F(1, 2*Q)
    return (F(1, 2*Q), F(1, 2*Q), parameter, parameter,
            (delta + 1)/(2*Q), (delta + 1)/(2*Q))
