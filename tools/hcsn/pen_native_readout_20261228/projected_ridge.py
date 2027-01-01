"""Lossless column selection for trusted PGX1 moments of up to eight training rows."""

from fractions import Fraction
from math import lcm
from struct import Struct

import numpy as np

if __package__:
    from . import exact_ridge as ridge
else:
    import exact_ridge as ridge


_DIM = 49
_CLASSES = 10
_BASE = Struct("<4sHBBB")
_SHORT = Struct("<4sHBBBB")
_PAIRS = tuple((i, j) for i in range(_DIM) for j in range(i, _DIM))


def _check(ok, reason):
    if not ok:
        raise ValueError(reason)


def _basis(gram, cap):
    """Fraction-free elimination on a positive semidefinite Gram matrix."""
    work = gram.copy()
    chosen = []
    denominator = 1
    for j in range(_DIM):
        pivot = work[j, j]
        if not pivot:
            continue
        _check(pivot > 0, "expected nonnegative pivots")
        chosen.append(j)
        if len(chosen) == cap:
            break
        col = work[j+1:, j:j+1]
        sub = work[j+1:, j+1:]
        sub[:] = (pivot * sub - col @ col.T) // denominator
        denominator = pivot
    return chosen


def _scaled_inverse(matrix):
    """Compute an integer matrix and a positive common denominator for a small inverse."""
    n = len(matrix)
    rows = [[Fraction(v) for v in row] + [Fraction(i == j) for j in range(n)]
            for i, row in enumerate(matrix.tolist())]
    for k in range(n):
        pivot = rows[k][k]
        _check(pivot > 0, "principal submatrix must be positive definite")
        rows[k] = [x / pivot for x in rows[k]]
        for i, row in enumerate(rows):
            if i != k:
                factor = row[k]
                rows[i] = [x - factor * y for x, y in zip(row, rows[k], strict=True)]
    inv = [row[n:] for row in rows]
    den = lcm(*(x.denominator for row in inv for x in row))
    return np.array([[int(x * den) for x in row] for row in inv], dtype=object), den


def _chunks(values, width):
    return b"".join(int(x).to_bytes(width, "little", signed=True) for x in values)


def _fields(data, width):
    for start in range(0, len(data), width):
        yield int.from_bytes(data[start:start+width], "little", signed=True)


def _indices(columns):
    for i, col in enumerate(columns):
        for j in range(_DIM):
            if j not in columns[:i]:
                yield i, j


def project(body: bytes) -> bytes:
    """Take an exact_ridge contribution, preserving all moments and integer widths."""
    meta = ridge.layout(body)
    _check(meta.rows <= 8, "only small local contributions")
    a, b = meta.gram_width, meta.rhs_width
    start = _BASE.size
    split = start + a * len(_PAIRS)
    gram = np.empty((_DIM, _DIM), dtype=object)
    for (i, j), v in zip(_PAIRS, _fields(body[start:split], a), strict=True):
        gram[i, j] = gram[j, i] = v
    columns = _basis(gram, meta.rows)
    r = len(columns)
    _check(r > 0, "positive row count")
    payload = _SHORT.pack(b"PGP1", meta.rows, meta.exponent, a, b, r) + bytes(columns)
    payload += _chunks((gram[columns[i], j] for i, j in _indices(columns)), a)
    row = b * _CLASSES
    payload += b"".join(body[split+j*row:split+(j+1)*row] for j in columns)
    _check(restore(payload) == body, "expected an exact Gram and target pair")
    return payload


def restore(payload: bytes) -> bytes:
    """Recreate canonical PGX1. The caller verifies its retained identity separately."""
    _check(type(payload) is bytes and len(payload) >= _SHORT.size, "projected moments")
    magic, n, s, a, b, r = _SHORT.unpack_from(payload)
    _check(magic == b"PGP1" and 1 <= r <= n <= 8, "projection dimensions")
    _check(s <= 149 and 1 <= a <= 72 and 1 <= b <= 37, "projection widths")
    start = _SHORT.size + r
    split = start + a * (r * _DIM - r * (r-1) // 2)
    _check(len(payload) == split + b * r * _CLASSES, "projection extent")
    columns = list(payload[_SHORT.size:start])
    _check(columns == sorted(set(columns)) and columns[-1] < _DIM, "column order")
    parts = np.empty((r, _DIM), dtype=object)
    for (i, j), v in zip(_indices(columns), _fields(payload[start:split], a), strict=True):
        parts[i, j] = v
    for i in range(r):
        for j in range(i):
            parts[i, columns[j]] = parts[j, columns[i]]
    targets = np.array(list(_fields(payload[split:], b)), dtype=object).reshape(r, _CLASSES)
    inv, den = _scaled_inverse(parts[:, columns])
    joined = parts.T @ inv @ np.column_stack((parts, targets))
    _check(not np.any(joined % den), "nonintegral recovery")
    values = joined // den
    header = _BASE.pack(b"PGX1", n, s, a, b)
    gram = _chunks((values[i, j] for i, j in _PAIRS), a)
    body = header + gram + _chunks(values[:, _DIM:].flat, b)
    ridge.layout(body)
    return body
