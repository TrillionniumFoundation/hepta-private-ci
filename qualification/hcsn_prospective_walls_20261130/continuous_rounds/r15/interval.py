"""Outward fixed-point interval arithmetic. All decisions use integer endpoints."""
from fractions import Fraction
from functools import lru_cache
from math import isqrt


class Interval:
    __slots__ = ("lo", "hi")
    bits = 256
    scale = 1 << bits

    def __init__(self, lo, hi):
        self.lo, self.hi = lo, hi

    @classmethod
    def precision(cls, bits):
        cls.bits, cls.scale = bits, 1 << bits
        exp_at.cache_clear()

    @classmethod
    def of(cls, value):
        if isinstance(value, cls):
            return value
        if type(value) is int:
            exact = value * cls.scale
            return cls(exact, exact)
        q = Fraction(value)
        return cls(q.numerator * cls.scale // q.denominator,
                   -(-q.numerator * cls.scale // q.denominator))

    def __neg__(self):
        return Interval(-self.hi, -self.lo)

    def __add__(self, other):
        b = Interval.of(other)
        return Interval(self.lo + b.lo, self.hi + b.hi)

    __radd__ = __add__

    def __sub__(self, other):
        b = Interval.of(other)
        return Interval(self.lo - b.hi, self.hi - b.lo)

    def __rsub__(self, other):
        return Interval.of(other) - self

    def __mul__(self, other):
        if type(other) is int:
            return Interval(min(self.lo * other, self.hi * other),
                            max(self.lo * other, self.hi * other))
        b = Interval.of(other)
        if self.lo >= 0 and b.lo >= 0:
            lower, upper = self.lo*b.lo, self.hi*b.hi
        else:
            products = (self.lo*b.lo, self.lo*b.hi, self.hi*b.lo, self.hi*b.hi)
            lower, upper = min(products), max(products)
        return Interval(lower // self.scale, -(-upper // self.scale))

    __rmul__ = __mul__

    def __truediv__(self, other):
        if type(other) is int and other > 0:
            return Interval(self.lo // other, -(-self.hi // other))
        b = Interval.of(other)
        if b.lo <= 0 <= b.hi:
            raise ValueError("division interval contains zero")
        if b.hi < 0:
            return (-self)/(-b)
        lower_denominator = b.hi if self.lo >= 0 else b.lo
        upper_denominator = b.hi if self.hi <= 0 else b.lo
        return Interval(self.lo*self.scale//lower_denominator,
                        -(-self.hi*self.scale//upper_denominator))

    def __rtruediv__(self, other):
        return Interval.of(other) / self

    def sqrt(self):
        if self.lo < 0:
            raise ValueError("negative square-root endpoint")
        hi = isqrt(self.hi * self.scale)
        return Interval(isqrt(self.lo * self.scale), hi + (hi*hi < self.hi*self.scale))

    def abs_bound(self):
        bound = max(abs(self.lo), abs(self.hi))
        return Interval(bound, bound)

    def inflate(self, error):
        return Interval(self.lo - error.hi, self.hi + error.hi)

    def sign(self):
        return (self.lo > 0) - (self.hi < 0)

    def mid(self):
        point = (self.lo + self.hi) // 2
        return Interval(point, point)

    def exp(self):
        return Interval(exp_at(self.lo).lo, exp_at(self.hi).hi)

    def log(self):
        z = (self-1)/(self+1)
        if z.abs_bound().hi >= self.scale // 2:
            raise ValueError("log series requires |(x-1)/(x+1)| < 1/2")
        square = z*z
        power, total = z, z
        for k in range(1, self.bits):
            power *= square
            total += power/(2*k+1)
        return (2*total).inflate(2*(power*square).abs_bound()/(1-square))

    def tanh(self):
        e = (2*self).exp()
        return (e-1)/(e+1)

    def display(self, digits=14):
        """Decimal strings rounded outwards, including very small determinants."""
        return [decimal_bound(self.lo, self.scale, digits, False),
                decimal_bound(self.hi, self.scale, digits, True)]


I = Interval.of


@lru_cache(maxsize=1024)
def exp_at(x):
    if x < 0:
        return 1/exp_at(-x)
    n = 0
    while x*8 > Interval.scale << n:
        n += 1
    z = Interval(x, x)/(1 << n)
    term = total = I(1)
    for k in range(1, Interval.bits//4+1):
        term = term*z/k
        total += term
    remainder = term*z/(k+1)/(1-z)
    total = Interval(total.lo, total.hi+remainder.hi)
    for _ in range(n):
        total *= total
    return total


def decimal_bound(x, scale, digits, upper):
    if x == 0:
        return "0"
    # Bound using an exact rational and choose a decimal exponent by comparison.
    mag = Fraction(abs(x), scale)
    exponent = len(str(abs(x))) - len(str(scale))
    while mag < Fraction(10)**exponent:
        exponent -= 1
    while mag >= Fraction(10)**(exponent+1):
        exponent += 1
    unit = Fraction(10)**(exponent-digits+1)
    q = Fraction(x, scale)/unit
    integer = -(-q.numerator//q.denominator) if upper else q.numerator//q.denominator
    return f"{integer}e{exponent-digits+1}"


def det(matrix):
    """A pivot enclosure gives a certified signed product of pivots."""
    a = [list(row) for row in matrix]
    lo = hi = 1
    pivots = []
    for j in range(len(a)):
        k = max(range(j, len(a)), key=lambda i: abs(a[i][j].lo+a[i][j].hi))
        a[j], a[k] = a[k], a[j]
        pivot = a[j][j]
        pivots.append(pivot)
        if not pivot.sign():
            raise ValueError(f"uncertified pivot {j}: {pivot.display()}")
        factor = pivot if k == j else -pivot
        products = (lo*factor.lo, lo*factor.hi, hi*factor.lo, hi*factor.hi)
        lo, hi = min(products), max(products)
        for i in range(j+1, len(a)):
            ratio = a[i][j]/pivot
            for col in range(j+1, len(a)):
                a[i][col] -= ratio*a[j][col]
    scale = Interval.scale**len(a)
    return [decimal_bound(lo, scale, 14, False), decimal_bound(hi, scale, 14, True)], pivots


def inverse(matrix):
    """Enclose each entry of the matrix inverse."""
    n = len(matrix)
    a = [list(row)+[I(int(i == j)) for j in range(n)] for i, row in enumerate(matrix)]
    for j in range(n):
        k = max(range(j, n), key=lambda i: abs(a[i][j].lo+a[i][j].hi))
        a[j], a[k] = a[k], a[j]
        pivot = a[j][j]
        a[j] = [x/pivot for x in a[j]]
        for i in range(n):
            if i != j:
                ratio = a[i][j]
                a[i] = [x-ratio*y for x, y in zip(a[i], a[j])]
    return [row[n:] for row in a]


def inf_norm(matrix):
    """Enclose the maximum absolute row sum."""
    absolute = [[Interval(min(abs(x.lo), abs(x.hi)) if x.sign() else 0,
                          x.abs_bound().hi) for x in row] for row in matrix]
    sums = [sum(row) for row in absolute]
    return Interval(max(x.lo for x in sums), max(x.hi for x in sums))
