"""Worst-case incremental utility over a Cartesian box. Exact, per episode."""
from fractions import Fraction as F
from itertools import product
from math import lcm


def _valid(a, b, q, h, p, f, d, cost):
    if not all(type(v) in (int, F) for v in (a, b, q, h, p, f, d, cost)):
        raise TypeError("use rational inputs")
    if not (a > 0 > b and 0 < q <= 1 and 0 <= f <= p <= 1 and
            0 <= h <= 1 and min(d, cost) >= 0):
        raise ValueError("outside the two-law box")


def guarantees(a, b, q, h, p, f, d, cost):
    """Return a maximizing deterministic rule (prefer abstention then blind)."""
    _valid(a, b, q, h, p, f, d, cost)
    u, v = (1-h)*(a-6*d), h*(b-6*d)
    # At nonpositive primary gain the least favorable law need not be h.
    # Only abstention is needed to attain the upper bound in that case.
    blind = max(0, q*(u+v))
    observe = q*(p*u+f*v) - cost
    if observe > blind:
        return "bit", observe
    return ("blind" if blind else "off"), blind


def corners(a, b, q, h, p, f, d):
    """Independently enumerate all endpoint laws, including repeated corners."""
    for theta, price, hit, false in product((0, h), (0, d), (p, 1), (0, f)):
        good = (1-theta)*q
        bad = theta*q
        def reward(x, y):
            return good*x*a + bad*y*b - (good*x+bad*y)*6*price
        yield reward(hit, false), reward(1-hit, 1-false)


def enumerate_rules(a, b, q, h, p, f, d, intervals=8):
    """Brute force with the fee subtracted separately (it is paid on every query)."""
    _valid(a, b, q, h, p, f, d, 0)
    if type(intervals) is not int or intervals < 1:
        raise ValueError("nonpositive grid")
    # The first upstream fraction has an 11,173-bit denominator.
    # Lift the three dimensions to integers once before the endpoint loop.
    loss = lcm(a.denominator, b.denominator, d.denominator)
    rate = lcm(p.denominator, f.denominator)
    def lifted(v, scale):
        return v.numerator*(scale//v.denominator)
    A, B, D = (lifted(x, loss) for x in (a, b, d))
    P, R = (lifted(x, rate) for x in (p, f))
    H, K = h.numerator, h.denominator
    den = K * loss * rate
    table = []
    for t, price, good, bad in product((0, H), (0, D), (P, rate), (0, R)):
        def raw(x, y):
            return (K-t)*x*A + t*y*B - ((K-t)*x+t*y)*6*price
        table.append((raw(good, bad), raw(rate-good, rate-bad)))
    blind = paid = 0
    for i, j in product(range(intervals+1), repeat=2):
        score = min(i*x+j*y for x, y in table)
        if i == j:
            blind = max(blind, score)
        paid = max(paid, score)
    return q*F(blind, den*intervals), q*F(paid, den*intervals)
