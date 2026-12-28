"""Opt-in exact PGX1 / PGP1 projection with a small integer border recurrence."""

from math import gcd
from operator import mul
from struct import Struct

import numpy as np

if __package__:
    from . import exact_ridge as exact
else:
    import exact_ridge as exact


_HEADER = Struct("<4sHBBBB")
_ORIGINAL = Struct("<4sHBBB")
_DIM = 49
_CLASSES = 10
_INDEX = tuple(tuple(min(i, j) * (97 - min(i, j)) // 2 + max(i, j)
                     for j in range(_DIM)) for i in range(_DIM))


def _require(ok, msg):
    if not ok:
        raise ValueError(msg)


def _quotient(x, y):
    q, rem = divmod(x, y)
    _require(rem == 0, "nonintegral recovery")
    return q


def _border(adj, det, col, diagonal):
    """Border a positive definite integer principal minor. None denotes dependence."""
    w = [sum(map(mul, row, col)) for row in adj]
    enlarged = det * diagonal - sum(map(mul, col, w))
    _require(enlarged >= 0, "expected nonnegative pivots")
    if not enlarged:
        return None
    rows = [
        [_quotient(enlarged * x + u * v, det) for x, v in zip(row, w, strict=True)] + [-u]
        for row, u in zip(adj, w, strict=True)
    ]
    rows.append([-x for x in w] + [det])
    return rows, enlarged


def _pivots(gram, limit):
    selected = []
    adj, det = [], 1
    for j, lookup in enumerate(_INDEX):
        col = [gram[lookup[i]] for i in selected]
        state = _border(adj, det, col, gram[lookup[j]])
        if state is not None:
            selected.append(j)
            if len(selected) == limit:
                break
            adj, det = state
    return selected


def _pack(values, width):
    return b"".join(v.to_bytes(width, "little", signed=True) for v in values)


def _integers(data, width):
    return [int.from_bytes(data[i:i + width], "little", signed=True)
            for i in range(0, len(data), width)]


def project(body: bytes) -> bytes:
    """Emit the existing PGP1 layout. Check every input and the full sender round trip."""
    meta, gram, rhs = exact._read(body)
    _require(meta.rows <= 8, "only small local contributions")
    cols = _pivots(gram, meta.rows)
    r = len(cols)
    _require(r > 0, "positive row count")
    a, b = meta.gram_width, meta.rhs_width
    msg = _HEADER.pack(b"PGP1", meta.rows, meta.exponent, a, b, r) + bytes(cols)
    before = set()
    values = []
    labels = []
    for col in cols:
        values.extend(gram[t] for j, t in enumerate(_INDEX[col]) if j not in before)
        labels.extend(rhs[col * _CLASSES:(col + 1) * _CLASSES])
        before.add(col)
    msg += _pack(values, a) + _pack(labels, b)
    _require(restore(msg) == body, "expected an exact Gram and target pair")
    return msg


def _recover(cols, rows, targets):
    adj, det = [], 1
    for i, c in enumerate(cols):
        state = _border(adj, det, [rows[i][j] for j in cols[:i]], rows[i][c])
        _require(state is not None, "principal submatrix must be positive definite")
        adj, det = state
    # Only solve for columns omitted from the wire. Cancel a common factor
    # before the larger matrix multiplication. Arithmetic stays in Python ints.
    other = [j for j in range(_DIM) if j not in cols]
    x = np.array(rows, dtype=object)[:, other]
    coeff = x.T @ np.array(adj, dtype=object)
    common = gcd(det, *coeff.flat)
    if common > 1:
        det //= common
        coeff //= common
    t = np.array(targets, dtype=object).reshape(len(cols), _CLASSES)
    right = np.column_stack((x, t))
    out = [coeff[i] @ right[:, i:] for i in range(len(other))]
    gram = [0] * (_DIM * (_DIM + 1) // 2)
    rhs = [0] * (_DIM * _CLASSES)
    for i, c in enumerate(cols):
        for j, value in enumerate(rows[i]):
            gram[_INDEX[c][j]] = value
        rhs[c * _CLASSES:(c + 1) * _CLASSES] = targets[i * _CLASSES:(i + 1) * _CLASSES]
    for i, (c, row) in enumerate(zip(other, out, strict=True)):
        for j in range(i, len(other)):
            gram[_INDEX[c][other[j]]] = _quotient(row[j-i], det)
        rhs[c * _CLASSES:(c + 1) * _CLASSES] = [
            _quotient(x, det) for x in row[len(other)-i:]
        ]
    return gram, rhs


def restore(payload: bytes) -> bytes:
    """Check the compact body and return the same validated PGX1 integer record."""
    _require(type(payload) is bytes and len(payload) >= _HEADER.size, "projected moments")
    magic, n, s, a, b, rank = _HEADER.unpack_from(payload)
    _require(magic == b"PGP1" and 1 <= rank <= n <= 8, "projection dimensions")
    _require(s <= 149 and 1 <= a <= 72 and 1 <= b <= 37, "projection widths")
    start = _HEADER.size + rank
    split = start + a * (rank * _DIM - rank * (rank - 1) // 2)
    _require(len(payload) == split + b * rank * _CLASSES, "projection extent")
    cols = list(payload[_HEADER.size:start])
    _require(cols == sorted(set(cols)) and cols[-1] < _DIM, "column order")
    values = iter(_integers(payload[start:split], a))
    rows = []
    prior = {}
    for i, c in enumerate(cols):
        rows.append([rows[prior[j]][c] if j in prior else next(values) for j in range(_DIM)])
        prior[c] = i
    gram, rhs = _recover(cols, rows, _integers(payload[split:], b))
    body = _ORIGINAL.pack(b"PGX1", n, s, a, b) + _pack(gram, a) + _pack(rhs, b)
    exact.layout(body)
    return body
