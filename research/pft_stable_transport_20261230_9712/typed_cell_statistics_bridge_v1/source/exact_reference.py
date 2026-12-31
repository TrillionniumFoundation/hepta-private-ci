"""Small exact linear algebra. Every arithmetic result has a finite bit cap."""
from fractions import Fraction
from limits_work import MAX_DIM, MAX_AXIS


ZERO = Fraction(0)
ONE = Fraction(1)


def vector(value, size, work, cap=MAX_DIM):
    work.check(type(value) is tuple and 1 <= size <= cap
               and len(value) == size, "vector shape/type")
    for entry in value:
        work.rational(entry)
    return value


def matrix(value, rows, columns, work):
    work.check(type(value) is tuple and 1 <= rows <= MAX_DIM
               and 1 <= columns <= MAX_DIM and len(value) == rows,
               "matrix shape/type")
    for row in value:
        vector(row, columns, work)
    return value


def transpose(value):
    return tuple(tuple(row[j] for row in value) for j in range(len(value[0])))


def zeros(rows, columns):
    return tuple(tuple(ZERO for _ in range(columns)) for _ in range(rows))


def add_matrix(left, right, work):
    return tuple(tuple(work.add(x, y) for x, y in zip(lrow, rrow))
                 for lrow, rrow in zip(left, right))


def add_vector(left, right, work):
    return tuple(work.add(x, y) for x, y in zip(left, right))


def scale_matrix(value, scalar, work):
    return tuple(tuple(work.mul(scalar, x) for x in row) for row in value)


def dot(left, right, work):
    total = ZERO
    for x, y in zip(left, right):
        total = work.add(total, work.mul(x, y))
    return total


def multiply(left, right, work):
    columns = transpose(right)
    return tuple(tuple(dot(row, col, work) for col in columns) for row in left)


def matvec(value, point, work):
    return tuple(dot(row, point, work) for row in value)


def quadratic(point, value, work):
    return dot(point, matvec(value, point, work), work)


def psd(value, work, strict=False):
    n = len(value)
    matrix(value, n, n, work)
    for i in range(n):
        for j in range(i):
            work.check(value[i][j] == value[j][i], "matrix not symmetric")
    residual = [list(row) for row in value]
    rank = 0
    for k in range(n):
        pivot = residual[k][k]
        work.check(pivot >= ZERO, "negative Schur pivot")
        if pivot == ZERO:
            work.check(not strict, "positive definite metric required")
            for i in range(k + 1, n):
                work.check(residual[i][k] == ZERO, "zero diagonal/offdiagonal")
            continue
        rank += 1
        for i in range(k + 1, n):
            for j in range(i, n):
                term = work.div(work.mul(residual[i][k], residual[k][j]), pivot)
                new = work.sub(residual[i][j], term)
                residual[i][j] = new
                residual[j][i] = new
    return rank


def solve_columns(left, right, work):
    """Canonical RREF solution: every nonpivot unknown is exactly zero."""
    n, width = len(left), len(right[0])
    matrix(left, n, n, work)
    matrix(right, n, width, work)
    augmented = [list(left[i]) + list(right[i]) for i in range(n)]
    pivots = []
    row_index = 0
    for column in range(n):
        pivot_row = next((i for i in range(row_index, n)
                          if augmented[i][column] != ZERO), None)
        if pivot_row is None:
            continue
        augmented[row_index], augmented[pivot_row] = (
            augmented[pivot_row], augmented[row_index])
        pivot = augmented[row_index][column]
        for j in range(n + width):
            augmented[row_index][j] = work.div(augmented[row_index][j], pivot)
        for i in range(n):
            if i == row_index:
                continue
            coefficient = augmented[i][column]
            if coefficient == ZERO:
                continue
            for j in range(n + width):
                augmented[i][j] = work.sub(
                    augmented[i][j], work.mul(coefficient, augmented[row_index][j]))
        pivots.append(column)
        row_index += 1
        if row_index == n:
            break
    for i in range(row_index, n):
        work.check(all(augmented[i][j] == ZERO for j in range(n)),
                   "RREF internal zero-row invariant")
        work.check(all(augmented[i][j] == ZERO for j in range(n, n + width)),
                   "incompatible singular linear system")
    answer = [[ZERO] * width for _ in range(n)]
    for i, column in enumerate(pivots):
        answer[column] = augmented[i][n:]
    answer = tuple(tuple(row) for row in answer)
    work.check(multiply(left, answer, work) == right, "original linear residual")
    return answer, len(pivots)


def solve_vector(left, right, work):
    vector(right, len(left), work)
    answer, rank = solve_columns(left, tuple((x,) for x in right), work)
    return tuple(row[0] for row in answer), rank


def flatten_blocks(blocks, work):
    flat = tuple(x for block in blocks for x in block)
    vector(flat, len(flat), work, cap=MAX_AXIS)
    return flat
