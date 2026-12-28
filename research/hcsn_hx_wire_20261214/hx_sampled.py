"""A finite interval proof of recurrent crossings for the sampled isolated cell.

Use python3 hx_sampled.py for the exact-knot map. Add --compare to also
compare its polynomial coefficients to the in-memory float64 encoder.
"""
from argparse import ArgumentParser
from collections import Counter
from functools import lru_cache
import json

from hx_crossing import I, S, beta, channels, check, d, eps, zero


GRID = 1024
N = 1012
H = I(38, 100)
G = I(18, 10)
ERROR = S // 10**7


@lru_cache(None)
def knot(i):
    if i == 0:
        return zero, I(1), zero, zero
    x = i*S // GRID
    return channels(x, x)


def hermite(y, z, dy, dz):
    """Polynomial coefficients in ascending powers of normalized knot offset."""
    b = dy/GRID
    e = dz/GRID
    return y, b, 3*(z-y) - 2*b - e, 2*(y-z) + b + e


@lru_cache(None)
def cell(i):
    c, p, cx, px = knot(i)
    C, P, Cx, Px = knot(i+1)
    # Derivatives with respect to x have quadratic Bernstein coefficients.
    # Check the coordinate monotonicities on the entire knot interval.
    for dc, dp in [(cx, px), (3*GRID*(C-c)-cx-Cx, 3*GRID*(P-p)-px-Px), (Cx, Px)]:
        check(dp.hi <= 0, "panic slope")
        check((1-H*(1+beta*dc+G*dp)).lo > 0, "margin update slope")
    return hermite(c, C, cx, Cx), hermite(p, P, px, Px)


def forces(k):
    """Enclose C(k/S), P(k/S) for the exact-knot Hermite map."""
    if k <= 0:
        return zero, I(1)
    i, rem = divmod(k*GRID, S)
    check(i < N, "verified table domain")
    t = I.raw(rem, rem)
    return tuple(a+t*(b+t*(c+t*e)) for a, b, c, e in cell(i))


C0, P0 = forces(d.lo)


def step(x, u):
    cl, pl = forces(x.lo)
    ch, ph = forces(x.hi)
    drift_l, drift_h = G*(pl-P0), G*(ph-P0)
    xl = I.raw(x.lo, x.lo)
    xh = I.raw(x.hi, x.hi)
    low = (1-H)*xl + H*(d-beta*(cl-C0)-drift_l+u)
    high = (1-H)*xh + H*(d-beta*(ch-C0)-drift_h+u)
    recovery = (1-H*eps)*u + H*eps*I.raw(drift_h.lo, drift_l.hi)
    return I.raw(low.lo-ERROR, high.hi+ERROR), I.raw(recovery.lo-ERROR, recovery.hi+ERROR)


def inside(x, u):
    return (-38*S//100 <= x.lo <= x.hi <= -21*S//100 and
            -30*S//100 <= u.lo <= u.hi <= -5*S//100)


def verify():
    check(S % GRID == 0, "integer knots")
    for i in range(N):
        cell(i)
    # A one-step drive v=10/57 in the isolated cell sends (d,0) to (.35,0).
    perturbation = I.raw(-ERROR, ERROR)
    x, u = I(35, 100) + perturbation, perturbation
    for k in range(1, 50):
        x, u = step(x, u)
        if inside(x, u):
            break
    check(inside(x, u), "entry")
    returns = Counter()
    nx, nu = 8, 100
    for i in range(nx):
        for j in range(nu):
            x = I(-38, 100) + I.raw(i*S, (i+1)*S)*I(17, 100*nx)
            u = I(-30, 100) + I.raw(j*S, (j+1)*S)*I(25, 100*nu)
            for t in range(1, 26):
                x, u = step(x, u)
                if t == 14:
                    check(x.lo > 4*S//10, "positive excursion")
                if t >= 23 and inside(x, u):
                    returns[t] += 1
                    break
            else:
                raise ArithmeticError(("return failed", i, j))
    return dict(entry_step=k, boxes=nx*nu, returns=dict(returns),
                error_denominator=S//ERROR, verified_segments=N)


def compare():
    """Compare input coefficients as dyadic rational numbers, before evaluation."""
    import flow
    check((flow.D, flow.DT, flow.RATE, flow.DRIVE) == (.32, .38, .4, .45), "encoder settings")
    worst = 0
    for i in range(N):
        for reference, spline in zip(cell(i), [flow._CALL, flow._PANIC]):
            check(spline.x[i] == i/GRID and spline.x[i+1] == (i+1)/GRID, "encoder grid")
            bound = 0
            for power, target in enumerate(reference):
                num, den = float(spline.c[3-power, i]).as_integer_ratio()
                diff = I(num, den*GRID**power) - target
                bound += max(abs(diff.lo), abs(diff.hi))
            worst = max(worst, bound)
    check(worst < S//10**9, "encoder coefficient mismatch")
    return dict(force_error_numerator=worst, force_error_denominator=S)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--compare", action="store_true")
    result = verify()
    if parser.parse_args().compare:
        result["encoder"] = compare()
    print(json.dumps(result, indent=2))
