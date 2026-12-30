"""Integer interval proof for the G in [1.79, 1.81] single-cell continuous oscillator.

All calculations affecting decisions use integers. See HX_DERIVATION.md.
"""
from functools import lru_cache
from math import isqrt, factorial
import json


S = 10**20


def check(condition, what):
    if not condition:
        raise ArithmeticError(what)


class I:
    """Interval [lo/S, hi/S] with outward rounding. I(n,d) encloses n/d."""
    __slots__ = ("lo", "hi")

    def __init__(self, n, d=1):
        check(isinstance(n, int) and isinstance(d, int) and d > 0, "rational arguments")
        self.lo, self.hi = n*S // d, -(-n*S // d)

    @classmethod
    def raw(cls, lo, hi):
        check(lo <= hi, "interval orientation")
        a = cls.__new__(cls)
        a.lo, a.hi = lo, hi
        return a

    def __add__(x, y):
        if isinstance(y, int):
            return I.raw(x.lo + y*S, x.hi + y*S)
        return I.raw(x.lo + y.lo, x.hi + y.hi)

    __radd__ = __add__

    def __neg__(x):
        return I.raw(-x.hi, -x.lo)

    def __sub__(x, y):
        return x + (-y)

    def __rsub__(x, y):
        return -x + y

    def __mul__(x, y):
        if isinstance(y, int):
            return I.raw(min(x.lo*y, x.hi*y), max(x.lo*y, x.hi*y))
        p = (x.lo*y.lo, x.lo*y.hi, x.hi*y.lo, x.hi*y.hi)
        return I.raw(min(p) // S, -(-max(p) // S))

    __rmul__ = __mul__

    def recip(x):
        check(x.lo*x.hi > 0, "zero in denominator")
        return I.raw(S*S // x.hi, -(-S*S // x.lo))

    def __truediv__(x, y):
        if isinstance(y, int) and y > 0:
            return I.raw(x.lo // y, -(-x.hi // y))
        return x*(I(y) if isinstance(y, int) else y).recip()

    def __rtruediv__(x, y):
        return x.recip()*y

    def sqrt(x):
        return I.raw(isqrt(x.lo*S), isqrt(x.hi*S) + 1)


# Fixed-point Horner evaluation. For |t|<=3, the degree-40 exponential
# remainder <= 2*3^41/41!. For the normal integral after term 40 the error
# <= 3*(9/2)^41/(83*41!). Both are <1/S.
check(2 * 3**41 * S < factorial(41), "exp remainder")
check(3 * 9**41 * S < 2**41 * 83 * factorial(41), "CDF remainder")


@lru_cache(None)
def _endpoint(k, normal):
    check(abs(k) <= 3*S, "Taylor domain")
    x = I.raw(k, k)
    t = -x*x/2 if normal else x
    y = I(1, 81) if normal else I(1)
    for j in range(39, -1, -1):
        y = t*y/(j + 1) + (I(1, 2*j + 1) if normal else 1)
    if normal:
        y = I(1, 2) + PHI0*x*y
    return y + I.raw(-1, 1)


def exp(x):
    return I.raw(_endpoint(x.lo, False).lo, _endpoint(x.hi, False).hi)


def cdf(x):
    return I.raw(_endpoint(x.lo, True).lo, _endpoint(x.hi, True).hi)


def atan_inv(n):
    # Alternating series through k=19 with next term upper bound.
    check((2*20 + 1)*n**41 > S, "atan remainder")
    return sum(I((-1)**k, (2*k + 1)*n**(2*k + 1)) for k in range(20)) + I.raw(0, 1)



# Machin formula for pi and default HX coefficients.
PI = 16*atan_inv(5) - 4*atan_inv(239)
PHI0 = 1/(2*PI).sqrt()
r, delta, sigma, m, R = I(8, 100), I(4, 100), I(3, 10), 2, I(11, 100)
alpha, tax, coupon = I(6, 10), I(27, 100), I(1, 10)
a = (r - delta)/(sigma*sigma) - I(1, 2)
s = sigma*I(m).sqrt()
cR = coupon/(m*R)
D = (I(1, m) - cR)*exp(-R*m)
K = (1 - tax)*coupon + (I(1, m) - cR)*(1 - exp(-R*m))
d, beta, eps = I(32, 100), I(8, 10), I(4, 10)
gain = I.raw(179*S // 100, 181*S // 100)
zero = I(0)


def z(q):
    return (a*a + 2*q/(sigma*sigma)).sqrt()


kappa = a + z(r)


def hit(x, q):
    Z = z(q)
    u = x/s
    left = exp(-(a + Z)*x)*cdf(Z*s - u)
    right = exp(-(a - Z)*x)*cdf(-Z*s - u)
    w = exp(-(u + a*s)*(u + a*s)/2 - q*m)
    return left + right, -(a + Z)*left - (a - Z)*right - 2*PHI0*w/s


def resolvent(x):
    """Direct mathematical expression on the short range needed here."""
    L = exp(-kappa*x)
    lx = -kappa*L
    hr, hrx = hit(x, r)
    def j(q):
        h, hx = hit(x, q)
        w = exp((r - q)*m)
        return (h - L + w*(L - hr))/(r - q), (hx - lx + w*(lx - hrx))/(r - q)
    return L, lx, j(zero), j(R)


_, _, (_, j0), (_, jR) = resolvent(zero)
B = (K*kappa/r + D*j0 + cR*jR)/(1 + kappa + alpha*jR/m)
Q = alpha*B/m - cR
check(B.lo > 0 and D.lo > 0 and Q.hi < 0, "monotone channels")


@lru_cache(None)
def channels(lo, hi):
    if hi <= 0:
        return zero, I(1), zero, zero
    x = I.raw(max(0, lo), hi)
    L, lx, (v0, u0), (vR, uR) = resolvent(x)
    e = B*exp(x) - K/r + (K/r - B)*L - D*v0 + Q*vR
    ex = B*exp(x) + (K/r - B)*lx - D*u0 + Q*uR
    f, fx = hit(x, zero)
    # The slope bound is used only on bins within the positive half-line.
    return e/(B + e), f*(2 - f), B*ex/((B + e)*(B + e)), 2*(1 - f)*fx


cd, pd, _, _ = channels(d.lo, d.hi)


def secants(side, near, far):
    # Bound (channel(y)-channel(d))/(y-d) for |y-d| in [near,far].
    lo, hi = sorted((d.lo + side*near, d.lo + side*far))
    if near == 0:
        check(lo > 0, "derivative range")
        return channels(lo, hi)[2:]
    cl, pl, _, _ = channels(lo, lo)
    ch, ph, _, _ = channels(hi, hi)
    dx = I.raw(lo, hi) - d
    return (I.raw(cl.lo, ch.hi) - cd)/dx, (I.raw(ph.lo, pl.hi) - pd)/dx


# Vertices (x,recovery), in exact millionths.
VERTICES = [
    (320000, -386090),
    (221883, -327670),
    (126780, -254256),
    (51806, -174361),
    (5758, -96567),
    (-14008, -25896),
    (-14850, 36358),
    (-3003, 91167),
    (17032, 138895),
    (42372, 178914),
    (71427, 211112),
    (103434, 235303),
    (138179, 251238),
    (175850, 258599),
    (216961, 256980),
    (262286, 245850),
    (312738, 224541),
    (369033, 192310),
    (430993, 148577),
    (496520, 93431),
    (560951, 28282),
    (617901, -43829),
    (661551, -118730),
    (688585, -192141),
    (698475, -260445),
    (692551, -320908),
    (672861, -371515),
    (641328, -410708),
    (599243, -437137),
    (546986, -449458),
    (483904, -446171),
    (408537, -425571),
]


def verify():
    # Vertices relative to equilibrium. Millionths have exact representation.
    vertices = [(I(x, 10**6) - d, I(u, 10**6)) for x, u in VERTICES]
    check(all(x.lo == x.hi and u.lo == u.hi for x, u in vertices), "exact vertices")
    edges = list(zip(vertices, vertices[1:] + vertices[:1]))
    for (x, u), (y, v) in edges:
        check((y*u - v*x).lo > 0, "orientation")
    check(sum(x.lo >= 0 > y.lo for (x, u), (y, v) in edges) == 1, "winding")
    check(min(x for x, u in VERTICES) < 0, "polygon reaches negative x")
    accepted = []

    def inspect(side, near, far):
        if near == 0 and far > S // 10000:
            return split(side, near, far)
        c, p = secants(side, near, far)
        # Every radial contraction t>0 reaching the bin satisfies side*X >= near.
        # At fixed secants n dot F / t is affine on the clipped edge.
        lower = None
        for (x, u), (y, v) in edges:
            if max(side*x.lo, side*y.lo) < near:
                continue
            nx = u - v
            nu = y - x

            def form(X, U):
                f1 = -(1 + beta*c + gain*p)*X + U
                f2 = eps*(gain*p*X - U)
                return nx*f1 + nu*f2

            points = [(X, U) for X, U in ((x, u), (y, v)) if side*X.lo >= near]
            if len(points) == 1:
                X = I.raw(side*near, side*near)
                points.append((X, u + (X - x)*(v - u)/(y - x)))
            for point in points:
                low = form(*point).lo
                if low <= 0:
                    return split(side, near, far)
                lower = low if lower is None else min(lower, low)
        check(lower is not None, "empty edge set")
        accepted.append(lower)

    def split(side, near, far):
        check(far - near > S // 10**10, "unresolved subinterval")
        mid = (near + far) // 2
        inspect(side, near, mid)
        inspect(side, mid, far)

    for side in [-1, 1]:
        inspect(side, 0, max(side*x.lo for x, u in vertices))
    return dict(gain_interval=["1.79", "1.81"], intervals=len(accepted), vertices=len(vertices),
                min_outward_numerator=min(accepted), denominator=S)


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
