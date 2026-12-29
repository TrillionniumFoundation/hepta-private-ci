"""Bounded exact algebra support. Source only; no module-level computation.

This module never converts a float into a purported exact derivative. Supplied
Fractions are algebraic data. Their relationship to a real forward/adjoint must
be independently admitted by the caller.
"""
from fractions import Fraction

INPUT_BITS = 256
INTERMEDIATE_BITS = 4096
MAX_CONSTRAINTS = 8
MAX_FACES = 256
MAX_ARITHMETIC = 300000
MAX_RECORDS = 270


class AlgebraLimit(ValueError):
    pass


def rational(value):
    if type(value) is int:
        value = Fraction(value)
    if type(value) is not Fraction:
        raise TypeError("Exact Fraction or int required; bool/float rejected")
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > INPUT_BITS:
        raise AlgebraLimit("Predeclared rational input bit limit")
    return value


def vector(values, length=None):
    if type(values) is not tuple or (length is not None and len(values) != length):
        raise ValueError("Explicit immutable exact vector and length")
    return tuple(rational(x) for x in values)


class Work:
    def __init__(self):
        self.operations = 0

    def checked(self, value):
        self.operations += 1
        if self.operations > MAX_ARITHMETIC:
            raise AlgebraLimit("Predeclared arithmetic operation limit")
        if type(value) is not Fraction:
            raise TypeError("Internal rational arithmetic only")
        if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > INTERMEDIATE_BITS:
            raise AlgebraLimit("Predeclared intermediate bit limit")
        return value

    def add(self, a, b):
        return self.checked(a + b)

    def sub(self, a, b):
        return self.checked(a - b)

    def mul(self, a, b):
        return self.checked(a * b)

    def div(self, a, b):
        if not b:
            raise ZeroDivisionError("Exact zero divisor")
        return self.checked(a / b)

    def dot(self, a, b):
        if len(a) != len(b):
            raise ValueError("Exact dot dimensions")
        out = Fraction(0)
        for x, y in zip(a, b):
            out = self.add(out, self.mul(x, y))
        return out


class Trace:
    """Require each public request, tested face and return to be retained.

    This is a callback ABI, not a filesystem durability implementation.
    The future runner must supply the actual store and absolute resource gate.
    """
    def __init__(self, retain):
        if not callable(retain):
            raise TypeError("Actual caller retention callback required")
        self.retain = retain
        self.records = 0

    def emit(self, label, value):
        self.records += 1
        if self.records > MAX_RECORDS:
            raise AlgebraLimit("Predeclared public-record limit")
        ack = self.retain(label, value)
        if (type(ack) is not dict or ack.get("durable") is not True
                or type(ack.get("sha256")) is not str
                or len(ack["sha256"]) != 64
                or any(c not in "0123456789abcdef" for c in ack["sha256"])):
            raise ValueError("No logical ACK without actual complete durable return")
        return ack


def matrix(values, dimension):
    if type(values) is not tuple or len(values) != dimension:
        raise ValueError("Exact square matrix")
    rows = tuple(vector(row, dimension) for row in values)
    if any(rows[i][j] != rows[j][i] for i in range(dimension) for j in range(dimension)):
        raise ValueError("Gram matrix must be exactly symmetric")
    return rows


def require_psd(rows, work):
    """Exact congruence elimination, including zero diagonal pivots."""
    a = [list(row) for row in rows]
    n = len(a)
    for k in range(n):
        pivot = a[k][k]
        if pivot < 0:
            raise ValueError("Gram matrix has a negative Schur pivot")
        if pivot == 0:
            if any(a[k][j] != 0 for j in range(k + 1, n)):
                raise ValueError("PSD zero diagonal requires the entire residual row zero")
            continue
        for i in range(k + 1, n):
            for j in range(i, n):
                adjustment = work.div(work.mul(a[i][k], a[k][j]), pivot)
                a[i][j] = work.sub(a[i][j], adjustment)
                a[j][i] = a[i][j]
    return True


def solve_nonsingular(rows, rhs, work):
    """Bounded exact Gauss-Jordan; None means singular, not infeasible."""
    n = len(rhs)
    a = [list(rows[i]) + [rhs[i]] for i in range(n)]
    for k in range(n):
        pivot_row = next((i for i in range(k, n) if a[i][k] != 0), None)
        if pivot_row is None:
            return None
        a[k], a[pivot_row] = a[pivot_row], a[k]
        pivot = a[k][k]
        for j in range(k, n + 1):
            a[k][j] = work.div(a[k][j], pivot)
        for i in range(n):
            if i == k:
                continue
            multiple = a[i][k]
            for j in range(k, n + 1):
                a[i][j] = work.sub(a[i][j], work.mul(multiple, a[k][j]))
    return tuple(a[i][n] for i in range(n))
