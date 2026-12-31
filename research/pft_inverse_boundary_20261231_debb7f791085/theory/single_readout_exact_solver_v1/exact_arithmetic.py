"""Bounded rational arithmetic and one common real quadratic extension.

Import performs no solve, matrix experiment, model, or native operation.
"""
from fractions import Fraction
from math import isqrt

MAX_WORK_BITS = 8192
MAX_RATIONAL_OPERATIONS = 1_000_000


class CapacityError(ValueError):
    """Resource domain rejection; this does not mean mathematical infeasibility."""


class Arithmetic:
    def __init__(self, max_operations=MAX_RATIONAL_OPERATIONS):
        if type(max_operations) is not int or not 1 <= max_operations <= MAX_RATIONAL_OPERATIONS:
            raise CapacityError("invalid rational operation budget")
        self.max_operations = max_operations
        self.operations = 0

    def check(self, x):
        if type(x) is not Fraction:
            raise TypeError("internal scalar must be Fraction")
        if max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > MAX_WORK_BITS:
            raise CapacityError("rational intermediate exceeds bit capacity")
        return x

    def tick(self):
        self.operations += 1
        if self.operations > self.max_operations:
            raise CapacityError("rational operation capacity exhausted")

    def add(self, a, b):
        self.check(a); self.check(b); self.tick()
        return self.check(a + b)

    def sub(self, a, b):
        self.check(a); self.check(b); self.tick()
        return self.check(a - b)

    def mul(self, a, b):
        self.check(a); self.check(b); self.tick()
        return self.check(a * b)

    def div(self, a, b):
        self.check(a); self.check(b); self.tick()
        if not b:
            raise ZeroDivisionError("exact rational zero divisor")
        return self.check(a / b)

    def neg(self, a):
        self.check(a); self.tick()
        return self.check(-a)

    def compare(self, a, b):
        self.check(a); self.check(b); self.tick()
        return (a > b) - (a < b)

    def dot(self, a, b):
        if len(a) != len(b):
            raise ValueError("dot dimensions")
        out = Fraction(0)
        for x, y in zip(a, b):
            out = self.add(out, self.mul(x, y))
        return out


class Field:
    """Q(sqrt(D)); positive rational squares fold to the rational field.

    canonical=True is for an untrusted witness: its D must be zero or
    positive nonsquare. It is not required to be square-free.
    """
    def __init__(self, radicand, arithmetic, canonical=False):
        self.arithmetic = arithmetic
        d = arithmetic.check(radicand)
        if d < 0:
            raise ValueError("negative real radicand")
        rn, rd = isqrt(d.numerator), isqrt(d.denominator)
        square = rn * rn == d.numerator and rd * rd == d.denominator
        if canonical and d and square:
            raise ValueError("noncanonical rational-square radicand")
        self.D = Fraction(0) if square else d
        self._rational_root = Fraction(rn, rd) if square else None

    def constant(self, value):
        if type(value) is int:
            value = Fraction(value)
        return Quad(self, value, Fraction(0))

    def element(self, real, radical):
        return Quad(self, real, radical)

    def root(self):
        if self._rational_root is not None:
            return self.constant(self._rational_root)
        return self.element(Fraction(0), Fraction(1))


class Quad:
    __slots__ = ("field", "a", "b")

    def __init__(self, field, real, radical):
        self.field = field
        self.a = field.arithmetic.check(real)
        self.b = field.arithmetic.check(radical)
        if not field.D and self.b:
            raise ValueError("nonzero radical coefficient in rational field")

    def _other(self, other):
        if isinstance(other, Quad):
            if other.field is not self.field:
                raise ValueError("different quadratic field instances")
            return other
        return self.field.constant(other)

    def __add__(self, other):
        other = self._other(other); a = self.field.arithmetic
        return self.field.element(a.add(self.a, other.a), a.add(self.b, other.b))

    __radd__ = __add__

    def __neg__(self):
        a = self.field.arithmetic
        return self.field.element(a.neg(self.a), a.neg(self.b))

    def __sub__(self, other):
        return self + (-self._other(other))

    def __rsub__(self, other):
        return self._other(other) - self

    def __mul__(self, other):
        other = self._other(other); a = self.field.arithmetic
        if not self.b:
            return self.field.element(a.mul(self.a, other.a), a.mul(self.a, other.b))
        if not other.b:
            return self.field.element(a.mul(self.a, other.a), a.mul(self.b, other.a))
        real = a.add(a.mul(self.a, other.a), a.mul(a.mul(self.b, other.b), self.field.D))
        radical = a.add(a.mul(self.a, other.b), a.mul(self.b, other.a))
        return self.field.element(real, radical)

    __rmul__ = __mul__

    def inverse(self):
        if self.is_zero():
            raise ZeroDivisionError("exact quadratic zero divisor")
        a = self.field.arithmetic
        norm = a.sub(a.mul(self.a, self.a), a.mul(a.mul(self.b, self.b), self.field.D))
        if not norm:
            raise ArithmeticError("nonzero element has zero field norm")
        return self.field.element(a.div(self.a, norm), a.div(a.neg(self.b), norm))

    def __truediv__(self, other):
        return self * self._other(other).inverse()

    def __eq__(self, other):
        if isinstance(other, Quad):
            return other.field is self.field and self.a == other.a and self.b == other.b
        if type(other) in (int, Fraction):
            return not self.b and self.a == other
        return False

    def is_zero(self):
        return not self.a and not self.b

    def sign(self):
        sa = (self.a > 0) - (self.a < 0)
        sb = (self.b > 0) - (self.b < 0)
        if not sb:
            return sa
        if not sa or sa == sb:
            return sb
        a = self.field.arithmetic
        cmp = a.compare(a.mul(self.a, self.a), a.mul(a.mul(self.b, self.b), self.field.D))
        return sa if cmp > 0 else sb if cmp < 0 else 0

    def absolute(self):
        return -self if self.sign() < 0 else self


def dot_quad(a, b, field):
    if len(a) != len(b):
        raise ValueError("quadratic dot dimensions")
    total = field.constant(0)
    for x, y in zip(a, b):
        total = total + x * y
    return total


def matvec_quad(matrix, vector, field):
    return [dot_quad([field.constant(x) for x in row], vector, field) for row in matrix]


def rational_system(matrix, rhs, n, arithmetic):
    """RREF with a zero-free-variable particular solution and a kernel basis.

    None means exactly inconsistent. A capacity exception is never mapped to
    inconsistency. Kernel vectors are columns; no orthogonality is claimed.
    """
    if type(n) is not int or not 0 <= n <= 32 or len(matrix) > 32:
        raise ValueError("rational system dimension")
    if len(matrix) != len(rhs) or any(len(row) != n for row in matrix):
        raise ValueError("rational system shape")
    rows = [[arithmetic.check(x) for x in row] + [arithmetic.check(y)]
            for row, y in zip(matrix, rhs)]
    pivots = []
    lead = 0
    for col in range(n):
        pivot = next((j for j in range(lead, len(rows)) if rows[j][col]), None)
        if pivot is None:
            continue
        rows[lead], rows[pivot] = rows[pivot], rows[lead]
        scale = rows[lead][col]
        rows[lead] = [arithmetic.div(x, scale) for x in rows[lead]]
        for j in range(len(rows)):
            if j == lead or not rows[j][col]:
                continue
            scale = rows[j][col]
            rows[j] = [arithmetic.sub(x, arithmetic.mul(scale, y))
                       for x, y in zip(rows[j], rows[lead])]
        pivots.append(col)
        lead += 1
        if lead == len(rows):
            break
    if any(not any(row[:n]) and row[n] for row in rows):
        return None
    particular = [Fraction(0) for _ in range(n)]
    for i, col in enumerate(pivots):
        particular[col] = rows[i][n]
    kernel = []
    for free in range(n):
        if free in pivots:
            continue
        vector = [Fraction(0) for _ in range(n)]
        vector[free] = Fraction(1)
        for i, col in enumerate(pivots):
            vector[col] = arithmetic.neg(rows[i][free])
        kernel.append(vector)
    return {"particular": particular, "kernel": kernel, "rank": len(pivots)}


def quadratic_system(matrix, rhs, n, field):
    """Solve a rational-coefficient system by independent real/radical parts."""
    ra = rational_system(matrix, [x.a for x in rhs], n, field.arithmetic)
    rb = rational_system(matrix, [x.b for x in rhs], n, field.arithmetic)
    if ra is None or rb is None:
        return None
    return [field.element(a, b) for a, b in zip(ra["particular"], rb["particular"])]


def require_psd(matrix, arithmetic):
    """Exact symmetric Schur test, including zero-diagonal off-diagonal rejection."""
    d = len(matrix)
    if not 1 <= d <= 16 or any(len(row) != d for row in matrix):
        raise ValueError("PSD matrix shape")
    if any(matrix[i][j] != matrix[j][i] for i in range(d) for j in range(d)):
        raise ValueError("Q is not exactly symmetric")
    a = [[arithmetic.check(x) for x in row] for row in matrix]
    for i in range(d):
        pivot = a[i][i]
        if pivot < 0:
            raise ValueError("Q is not positive semidefinite")
        if not pivot:
            if any(a[i][j] for j in range(i + 1, d)):
                raise ValueError("zero PSD diagonal has nonzero residual row")
            continue
        for j in range(i + 1, d):
            for k in range(j, d):
                product = arithmetic.div(arithmetic.mul(a[j][i], a[i][k]), pivot)
                a[j][k] = arithmetic.sub(a[j][k], product)
                a[k][j] = a[j][k]
    return True


def matvec_fraction(matrix, vector, arithmetic):
    return [arithmetic.dot(row, vector) for row in matrix]


def combine_columns(columns, coefficients, rows, arithmetic):
    if len(columns) != len(coefficients) or any(len(col) != rows for col in columns):
        raise ValueError("column combination dimensions")
    return [arithmetic.dot([col[i] for col in columns], coefficients) for i in range(rows)]
