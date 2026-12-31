"""Bounded exact arithmetic for a small rational reference; no model imports."""
from contextlib import contextmanager
from fractions import Fraction
import time

MAX_DIM = 32
MAX_BITS = 512
MAX_WORK = 100000
ZERO = Fraction(0)
ONE = Fraction(1)


class ReferenceError(ValueError):
    pass


class BudgetError(ReferenceError):
    pass


class Work:
    def __init__(self):
        self.counts = {}
        self.admitted = 0

    def step(self, kind):
        self.counts[kind] = self.counts.get(kind, 0) + 1
        if self.admitted >= MAX_WORK:
            self.counts["work_budget_refusals"] = self.counts.get("work_budget_refusals", 0) + 1
            raise BudgetError("WORK_LIMIT")
        self.admitted += 1

    def value(self, x):
        self.step("scalar_checks")
        if type(x) is int:
            if x.bit_length() > MAX_BITS:
                raise BudgetError("INTEGER_BITS")
            x = Fraction(x)
        if type(x) is not Fraction:
            raise ReferenceError("EXACT_RATIONAL_REQUIRED")
        if max(x.numerator.bit_length(), x.denominator.bit_length()) > MAX_BITS:
            raise BudgetError("FRACTION_BITS")
        return x

    def arithmetic(self, kind, a, b):
        a, b = self.value(a), self.value(b)
        self.step(kind + "_attempted")
        if kind == "add":
            r = a + b
        elif kind == "sub":
            r = a - b
        elif kind == "mul":
            r = a * b
        elif kind == "div":
            r = a / b
        else:
            raise ReferenceError("UNKNOWN_PRIMITIVE")
        self.counts[kind + "_returned"] = self.counts.get(kind + "_returned", 0) + 1
        r = self.value(r)
        self.counts[kind + "_validated"] = self.counts.get(kind + "_validated", 0) + 1
        return r

    def add(self, a, b):
        return self.arithmetic("add", a, b)

    def sub(self, a, b):
        return self.arithmetic("sub", a, b)

    def mul(self, a, b):
        return self.arithmetic("mul", a, b)

    def div(self, a, b):
        return self.arithmetic("div", a, b)

    def eq(self, a, b):
        a, b = self.value(a), self.value(b)
        self.step("rational_equality")
        return a == b

    def lt(self, a, b):
        a, b = self.value(a), self.value(b)
        self.step("rational_less_than")
        return a < b

    def total(self, values):
        out = ZERO
        for x in values:
            out = self.add(out, x)
        return out

    def snapshot(self):
        return {"admitted_work": self.admitted, "limit": MAX_WORK, "counts": dict(self.counts),
                "count_unit": "checked rational primitives and metadata events; Python internals charged by process CPU"}


@contextmanager
def traced(trace, name):
    if type(trace) is not dict or trace:
        raise ReferenceError("EMPTY_CALLER_TRACE_REQUIRED")
    wall, cpu = time.monotonic(), time.process_time()
    work = Work()
    trace.update(api=name, status="running", attempted=1, completed=0)
    try:
        yield work
    except BaseException as error:
        trace.update(status="failed", error_type=type(error).__name__, error=str(error)[:256])
        raise
    else:
        trace.update(status="completed", completed=1)
    finally:
        trace["work"] = work.snapshot()
        trace["wall_seconds"] = time.monotonic() - wall
        trace["cpu_seconds"] = time.process_time() - cpu


def matrix(raw, rows, cols, work):
    work.step("matrix_validation")
    if not (type(rows) is int and type(cols) is int and 1 <= rows <= MAX_DIM and 1 <= cols <= MAX_DIM):
        raise ReferenceError("MATRIX_AXIS_LIMIT")
    if type(raw) is not tuple or len(raw) != rows:
        raise ReferenceError("MATRIX_ROW_SHAPE")
    if any(type(row) is not tuple or len(row) != cols for row in raw):
        raise ReferenceError("MATRIX_COLUMN_SHAPE")
    return tuple(tuple(work.value(x) for x in row) for row in raw)


def transpose(a):
    return tuple(zip(*a))


def identity(n):
    return tuple(tuple(ONE if i == j else ZERO for j in range(n)) for i in range(n))


def multiply(a, b, work):
    if not a or not b or len(a[0]) != len(b):
        raise ReferenceError("MULTIPLICATION_SHAPE")
    return tuple(tuple(work.total(work.mul(a[i][k], b[k][j]) for k in range(len(b)))
                       for j in range(len(b[0]))) for i in range(len(a)))


def subtract(a, b, work):
    if len(a) != len(b) or any(len(x) != len(y) for x, y in zip(a, b)):
        raise ReferenceError("SUBTRACTION_SHAPE")
    return tuple(tuple(work.sub(x, y) for x, y in zip(ra, rb)) for ra, rb in zip(a, b))


def require_equal(a, b, work, code):
    if len(a) != len(b) or any(len(x) != len(y) for x, y in zip(a, b)):
        raise ReferenceError(code)
    if any(not work.eq(x, y) for ra, rb in zip(a, b) for x, y in zip(ra, rb)):
        raise ReferenceError(code)


def require_symmetric(a, work, code):
    if any(len(row) != len(a) for row in a):
        raise ReferenceError(code)
    if any(not work.eq(a[i][j], a[j][i]) for i in range(len(a)) for j in range(i)):
        raise ReferenceError(code)


def psd_rank(a, work):
    require_symmetric(a, work, "Q_NOT_SYMMETRIC")
    b = [list(row) for row in a]
    n = len(b)
    for k in range(n):
        if any(work.lt(b[i][i], ZERO) for i in range(k, n)):
            raise ReferenceError("NOT_PSD")
        pivot = next((i for i in range(k, n) if work.lt(ZERO, b[i][i])), None)
        if pivot is None:
            if any(not work.eq(b[i][j], ZERO) for i in range(k, n) for j in range(k, n)):
                raise ReferenceError("NOT_PSD")
            return k
        if pivot != k:
            work.step("symmetric_swap")
            b[k], b[pivot] = b[pivot], b[k]
            for row in b:
                row[k], row[pivot] = row[pivot], row[k]
        d = b[k][k]
        for i in range(k + 1, n):
            for j in range(i, n):
                value = work.sub(b[i][j], work.div(work.mul(b[i][k], b[j][k]), d))
                b[i][j] = value
                b[j][i] = value
        work.step("positive_pivot")
    return n


def solve_range(a, rhs, work):
    """Canonical free-zero solution; coefficient and RHS matrices stay separate."""
    n, width = len(a), len(rhs[0])
    if any(len(row) != n for row in a) or len(rhs) != n:
        raise ReferenceError("RANGE_SOLVE_SHAPE")
    aa, bb = [list(r) for r in a], [list(r) for r in rhs]
    pivots, row = [], 0
    for col in range(n):
        pivot = next((i for i in range(row, n) if not work.eq(aa[i][col], ZERO)), None)
        if pivot is None:
            continue
        aa[row], aa[pivot] = aa[pivot], aa[row]
        bb[row], bb[pivot] = bb[pivot], bb[row]
        d = aa[row][col]
        aa[row] = [work.div(x, d) for x in aa[row]]
        bb[row] = [work.div(x, d) for x in bb[row]]
        for i in range(n):
            if i == row or work.eq(aa[i][col], ZERO):
                continue
            factor = aa[i][col]
            aa[i] = [work.sub(x, work.mul(factor, y)) for x, y in zip(aa[i], aa[row])]
            bb[i] = [work.sub(x, work.mul(factor, y)) for x, y in zip(bb[i], bb[row])]
        pivots.append(col)
        row += 1
        work.step("rref_pivot")
        if row == n:
            break
    for i in range(row, n):
        if any(not work.eq(x, ZERO) for x in bb[i]):
            raise ReferenceError("QT_INCONSISTENT")
    out = [[ZERO for _ in range(width)] for _ in range(n)]
    for i, col in enumerate(pivots):
        out[col] = list(bb[i])
    return tuple(tuple(r) for r in out), tuple(pivots)


def gram(a, work):
    return multiply(transpose(a), a, work)
