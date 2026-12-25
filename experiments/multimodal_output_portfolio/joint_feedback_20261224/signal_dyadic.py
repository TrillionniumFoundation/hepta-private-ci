"""Outward dyadic arithmetic with integer-only Gaussian, exponential, square-root and pi bounds."""
from fractions import Fraction
from math import isqrt

BITS = 192
U = 1 << BITS


def require(ok):
    if not ok:
        raise ArithmeticError("invalid interval")


def ceil(n, d=U):
    return -((-n)//d)


class B:
    __slots__ = ("l", "h")

    def __init__(self, l, h):
        require(l <= h and type(l) is int and type(h) is int)
        self.l, self.h = l, h

    def __neg__(self):
        return B(-self.h, -self.l)

    def __add__(self, z):
        return B(self.l+z.l, self.h+z.h)

    def __sub__(self, z):
        return B(self.l-z.h, self.h-z.l)

    def __mul__(self, z):
        a, b, c, d = self.l*z.l, self.l*z.h, self.h*z.l, self.h*z.h
        return B(min(a, b, c, d)//U, ceil(max(a, b, c, d)))

    def __truediv__(self, z):
        require(z.l > 0)
        return self*B(U*U//z.h, ceil(U*U, z.l))

    def square(self):
        return squared(self.l, self.h)

    def sqrt(self):
        require(self.l >= 0)
        return B(isqrt(self.l*U), isqrt(self.h*U)+1)

    def subset(self, z):
        return z.l <= self.l <= self.h <= z.h

    def report(self, digits=14):
        return [self.l*10**digits//U, ceil(self.h*10**digits)]


def q(n, d=1):
    require(d > 0)
    return B(n*U//d, ceil(n*U, d))


def squared(l, h):
    a, b = l*l, h*h
    return B(0 if l <= 0 <= h else min(a, b)//U, ceil(max(a, b)))


def min_box(z):
    return B(min(v.l for v in z), min(v.h for v in z))


def atan(den):
    # The next term is positive after an even number of terms in the alternating series.
    s = sum(Fraction((-1)**i, (2*i+1)*den**(2*i+1)) for i in range(64))
    t = s+Fraction(1, 129*den**129)
    return B(s.numerator*U//s.denominator, ceil(t.numerator*U, t.denominator))


ONE, HALF, ZERO = q(1), q(1, 2), q(0)
PI = q(16)*atan(5)-q(4)*atan(239)
NORMAL = ONE/(q(2)*PI).sqrt()


def point_exp(n):
    """Enclose exp(n/U). Reduce to |argument| <= 1 and use the series with positive terms."""
    x = abs(n)
    require(x <= 128*U)
    a = b = l = h = U
    for k in range(1, 41):
        d = k*128*U
        a = a*x//d
        b = ceil(b*x, d)
        l += a
        h += b
    # The sum after term 40 is less than term 40 for every argument in [0,1].
    h += b
    for _ in range(7):
        l, h = l*l//U, ceil(h*h)
    if n < 0:
        return B(U*U//h, ceil(U*U, l))
    return B(l, h)


def exponential(b):
    return B(point_exp(b.l).l, point_exp(b.h).h)


def density(b):
    return NORMAL*exponential(-HALF*b.square())


def point_cdf(n):
    # H = (Phi(x)-.5)/rho(x) solves H'=1+xH. All coefficients are positive for x>=0.
    x = abs(n)
    require(x <= 10*U)
    y = x*x
    l = h = a = b = x
    for k in range(1, 257):
        d = (2*k+1)*U*U
        a, b = a*y//d, ceil(b*y, d)
        l += a
        h += b
        if 2*y <= (2*k+3)*U*U and b < (1 << 70):
            break
    require(2*y <= (2*k+3)*U*U)
    # Every omitted term is <= half its predecessor.
    z = B(l, h+b)*NORMAL*exponential(-HALF*squared(x, x))
    v = HALF+z if n >= 0 else HALF-z
    return B(max(0, v.l), min(U, v.h))


def cdf(b):
    return B(point_cdf(b.l).l, point_cdf(b.h).h)
