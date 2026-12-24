"""Outward interval arithmetic with integer endpoints and Taylor enclosures.

All returned quantities are integer multiples of 2**-128. Exp and normal CDF
have deliberately small domains. No calls to a floating-point transcendental.
"""

from fractions import Fraction
from math import isqrt, factorial

K = 1 << 128


class Box:
    __slots__ = ("l", "h")

    def __init__(self, lo, hi):
        if type(lo) != int or type(hi) != int or lo > hi:
            raise ValueError("bad integer endpoints")
        self.l = lo
        self.h = hi

    def __add__(self, v):
        if isinstance(v, int):
            a = v * K
            return Box(self.l + a, self.h + a)
        if not isinstance(v, Box):
            return NotImplemented
        return Box(self.l + v.l, self.h + v.h)

    __radd__ = __add__

    def __neg__(self):
        return Box(-self.h, -self.l)

    def __sub__(self, v):
        return self + (-v)

    def __rsub__(self, v):
        return -self + v

    def __mul__(self, v):
        if isinstance(v, int):
            if v < 0:
                return Box(self.h * v, self.l * v)
            return Box(self.l * v, self.h * v)
        if not isinstance(v, Box):
            return NotImplemented
        a, b, c, d = self.l, self.h, v.l, v.h
        p = (a * c, a * d, b * c, b * d)
        return Box(min(p) // K, -(-max(p) // K))

    __rmul__ = __mul__

    def __truediv__(self, v):
        if isinstance(v, int):
            if v < 0:
                return -self / (-v)
            return Box(self.l // v, -(-self.h // v))
        if not isinstance(v, Box):
            return NotImplemented
        return self * v.reciprocal()

    def __rtruediv__(self, v):
        return self.reciprocal() * v

    def reciprocal(self):
        if self.l <= 0 <= self.h:
            raise ZeroDivisionError
        return Box(K * K // self.h, -(-K * K // self.l))

    def sqrt(self):
        a = isqrt(self.l * K)
        b = isqrt(self.h * K)
        return Box(a, b + int(b * b < self.h * K))

    def norm(self):
        return max(abs(self.l), abs(self.h))

    def __repr__(self):
        return f"[{self.l/K:.14g},{self.h/K:.14g}]"


def Q(n, d=1):
    v = Fraction(n) / d
    a, b = v.numerator * K, v.denominator
    return Box(a // b, -(-a // b))


def span(x, y):
    return Box(x.l, y.h)


def atan_inverse(d):
    # 48 terms of atan(1/d), negative final term, next term positive.
    s = sum(((-1) ** n * Q(1, (2 * n + 1) * d ** (2 * n + 1)) for n in range(48)), Q(0))
    return Box(s.l, s.h + Q(1, 97 * d**97).h)


PI = 16 * atan_inverse(5) - 4 * atan_inverse(239)
NORMAL = 1 / (2 * PI).sqrt()
UNIT = Box(-1, 1)
assert 2 * K < 4**27 * factorial(27)
assert 4 * 8**81 * K < factorial(81) * 163
ODD = tuple(Q(1, 2 * i + 1) for i in range(81))


def exp(x):
    if x.norm() > 8 * K:
        raise ValueError("exponential enclosure domain")
    y = x / 32
    a = Q(1)
    for i in range(26, 0, -1):
        a = 1 + y * a / i
    a = a + UNIT
    for _ in range(5):
        a = a * a
    return a


def phi(x):
    return NORMAL * exp(-x * x / 2)


def endpoint(v):
    # Integrate the degree 80 Maclaurin polynomial in -x^2/2.
    if abs(v) > 4 * K:
        raise ValueError("normal enclosure domain")
    x = Box(v, v)
    y = -x * x / 2
    a = ODD[80]
    for i in range(79, -1, -1):
        a = ODD[i] + y * a / (i + 1)
    return Q(1, 2) + NORMAL * (x * a + UNIT)


def cdf(x):
    return span(endpoint(x.l), endpoint(x.h))


class Jet:
    """Enclosures for f, f', f'' and f''' over the same x interval."""

    __slots__ = ("v",)

    def __init__(self, *v):
        self.v = v

    def __neg__(self):
        return Jet(*(-a for a in self.v))

    def __add__(self, w):
        if isinstance(w, Jet):
            return Jet(*(a + b for a, b in zip(self.v, w.v)))
        return Jet(self.v[0] + w, *self.v[1:])

    __radd__ = __add__

    def __sub__(self, w):
        return self + (-w)

    def __rsub__(self, w):
        return -self + w

    def __mul__(self, w):
        if not isinstance(w, Jet):
            return Jet(*(a * w for a in self.v))
        x, a, b, c = self.v
        y, d, e, f = w.v
        return Jet(
            x * y, a * y + x * d, b * y + 2 * a * d + x * e, c * y + 3 * b * d + 3 * a * e + x * f
        )

    __rmul__ = __mul__

    def __truediv__(self, w):
        return Jet(*(a / w for a in self.v))


def power(x, k):
    a = exp(k * x)
    b = a * k
    c = b * k
    return Jet(a, b, c, c * k)


def gaussian(u, b):
    a = phi(u) * b
    return Jet(cdf(u), a, -a * u * b, a * (u * u - 1) * b * b)


class Curve:
    def __init__(self):
        r, delta, alpha, tax, coupon, sigma, q, m = map(
            Q, (".08", ".04", ".8", ".27", ".0066", ".30", ".11", "2")
        )
        var = sigma * sigma
        mu = r - delta - var / 2
        a = mu / var
        s = sigma * m.sqrt()
        z = (a * a + 2 * r / var).sqrt()
        zq = (a * a + 2 * q / var).sqrt()
        eta = z - a

        def b(y):
            return (cdf(y * s) - exp((z * z - y * y) * s * s / 2) * cdf(-z * s)) / (z + y)

        bs = b(zq) + b(-zq)
        A = (1 - coupon / q) / m
        D = A * exp(-q * m)
        cost = (1 - tax) * coupon + A - D
        B = (cost / eta + D * (b(a) + b(-a)) + (1 / m - A) * bs) / (
            delta / (eta - 1) + alpha / m * bs
        )
        coeff = alpha * B / m - coupon / (q * m)
        fx = -2 * phi(a * s) / s - 2 * a * cdf(a * s)
        gx = -a + zq * (1 - 2 * cdf(zq * s)) - 2 * phi(zq * s) / s
        jx = (2 * cdf(zq * s) - 1) / (var * zq)
        left = D * fx - coeff * gx
        rm = q * m
        right = -D / rm * fx + (A / rm - coeff) * gx + coeff / m * jx
        w = left / (left - right)
        assert left.l > 0 and right.h < 0 and w.l > 0 and w.h < K
        self.w, self.B = w, B
        self.c0, self.c1, self.c2 = D * (1 - w - w / rm), w * A / rm - coeff, w * coeff / m
        assert (self.c0 + self.c1).l > 0
        self.D, self.cost, self.coeff = D, cost, coeff
        self.var, self.mu, self.r, self.q, self.m, self.delta = var, mu, r, q, m, delta
        self.u = Q(".1")

    def moments(self, x):
        u, mu, r, q, m, delta, var = self.u, self.mu, self.r, self.q, self.m, self.delta, self.var
        variable = Jet(x, Q(1), Q(0), Q(0))

        def hit(t, d, drift=mu, moment=False):
            a = drift / var
            root = (a * a + 2 * d / var).sqrt()
            w = (t * var).sqrt()
            k = -1 / w
            hi = power(x, root - a) * gaussian(k * x - root * w, k)
            lo = power(x, -root - a) * gaussian(k * x + root * w, k)
            if moment:
                return hi + lo, variable * (lo - hi) / (var * root)
            return hi + lo

        def limit(d, drift):
            return power(x, -(drift + (drift * drift + 2 * d * var).sqrt()) / var)

        f = hit(u, 0)
        df = hit(u + m, 0) - f
        g, j = hit(u, q, moment=True)
        gm, jm = hit(u + m, q, moment=True)
        dg = gm - g
        p = (self.c0 * df + exp(q * u) * (self.c1 * dg + self.c2 * (jm - j - u * dg))) / (
            self.c0 + self.c1
        )
        tail = limit(r, mu) - hit(u, r)
        later = limit(r, mu) - hit(u + m, r)

        def carry(k, d):
            return (exp(-k * u) * d + exp(k * m) * later - tail) / k

        v = mu + var
        asset = power(x, Q(1)) * (
            exp(-delta * u) * (1 - hit(u, 0, v)) - limit(delta, v) + hit(u, delta, v)
        )
        fixed = (exp(-r * u) * (1 - f) - tail) / r
        c = exp(r * u) * (
            asset
            + (-self.cost * fixed - self.D * carry(r, df) + self.coeff * carry(r - q, dg)) / self.B
        )
        return f, 8 * c + 6 * (p + f - 1), c, p
