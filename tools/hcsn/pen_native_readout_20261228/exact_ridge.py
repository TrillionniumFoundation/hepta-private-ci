"""Research-only PGX1. Exact moments for a squared-target, 48-feature Pen readout."""

import math
import struct
from typing import Iterable, NamedTuple, Sequence

import numpy as np


_HEADER = struct.Struct("<4sHBBB")
_MAGIC = b"PGX1"
_DIM = 49
_CLASSES = 10
_UPPER = tuple((i, j) for i in range(_DIM) for j in range(i, _DIM))
_RHS = _DIM * _CLASSES
_MAX_FLOAT32 = ((1 << 24) - 1) << 104
_MAX_ROWS = 65535


class Layout(NamedTuple):
    """Sizes of a checked body. The two widths are bytes per signed integer."""

    rows: int
    exponent: int
    gram_width: int
    rhs_width: int


def _require(ok, msg):
    if not ok:
        raise ValueError(msg)


def _dyadic(word):
    """Return an exact integer numerator and smallest nonnegative denominator power."""
    exponent = (word >> 23) & 255
    _require(exponent != 255, "finite binary32 features required")
    m = word & 0x7FFFFF
    if exponent:
        m |= 1 << 23
    if not m:
        return 0, 0
    if word >> 31:
        m = -m
    power = max(exponent, 1) - 150
    if power >= 0:
        return m << power, 0
    cancelled = min(-power, (m & -m).bit_length() - 1)
    return m >> cancelled, -power - cancelled


def _width(values):
    magnitude = max(x if x >= 0 else ~x for x in values)
    return (magnitude.bit_length() + 8) // 8


def _write(rows, exponent, gram, rhs):
    a, b = _width(gram), _width(rhs)
    return (
        _HEADER.pack(_MAGIC, rows, exponent, a, b)
        + b"".join(x.to_bytes(a, "little", signed=True) for x in gram)
        + b"".join(x.to_bytes(b, "little", signed=True) for x in rhs)
    )


def _read(body):
    _require(type(body) is bytes and len(body) >= _HEADER.size, "expected a PGX1 body")
    magic, n, s, a, b = _HEADER.unpack_from(body)
    _require(magic == _MAGIC and n > 0 and s <= 149, "PGX1 header")
    _require(1 <= a <= 72 and 1 <= b <= 37, "integer width")
    split = _HEADER.size + a * len(_UPPER)
    _require(len(body) == split + b * _RHS, "PGX1 length")
    gram = [int.from_bytes(body[i:i + a], "little", signed=True)
            for i in range(_HEADER.size, split, a)]
    rhs = [int.from_bytes(body[i:i + b], "little", signed=True)
           for i in range(split, len(body), b)]
    _require((_width(gram), _width(rhs)) == (a, b), "nonminimal width")
    unit = 1 << s
    peak = _MAX_FLOAT32 * unit
    _require(max(map(abs, gram)) <= n * peak * peak, "Gram range")
    _require(max(map(abs, rhs)) <= n * peak, "RHS range")
    _require(gram[-1] == n * unit * unit, "intercept")
    _require(all(x >= 0 and x % unit == 0 for x in rhs[-_CLASSES:]), "class counts")
    for (i, j), x in zip(_UPPER, gram, strict=True):
        if i == j:
            _require(x >= 0, "negative squared sum")
        if j == _DIM - 1:
            _require(x == unit * sum(rhs[10 * i:10 * (i + 1)]), "class total")
    return Layout(n, s, a, b), gram, rhs


def layout(body: bytes) -> Layout:
    """Read the header and check lengths, ranges and simple count identities."""
    return _read(body)[0]


def contribute(features: np.ndarray, labels: np.ndarray) -> bytes:
    """Return exact local moments with a final column of ones and ten one-hot targets."""
    _require(type(features) is np.ndarray and features.dtype == np.dtype("<f4"),
             "little-endian float32 array required")
    _require(features.ndim == 2 and features.shape[1] == 48, "expected 48 features")
    n = len(features)
    _require(1 <= n <= _MAX_ROWS, "local row count")
    _require(type(labels) is np.ndarray and labels.shape == (n,)
             and labels.dtype.kind in "iu" and labels.min() >= 0 and labels.max() < 10,
             "integer labels in 0..9")
    words = features.view("<u4").flat
    s = max(_dyadic(int(x))[1] for x in words)
    design = np.empty((n, _DIM), dtype=object)
    for i, row in enumerate(features.view("<u4")):
        for j, word in enumerate(row):
            value, shift = _dyadic(int(word))
            design[i, j] = value << (s - shift)
        design[i, -1] = 1 << s
    # The object matrices contain only Python ints, including every intermediate sum.
    gram = design.T @ design
    rhs = design.T @ np.eye(_CLASSES, dtype=object)[labels]
    return _write(n, s, [gram[i, j] for i, j in _UPPER], rhs.ravel().tolist())


def merge(assigned: Iterable[tuple[int, bytes]], expected_rows: Sequence[int]) -> bytes:
    """Merge complete slots in any order. Raise on missing slots and retain no state."""
    counts = tuple(expected_rows)
    _require(counts and all(type(n) is int and n > 0 for n in counts)
             and sum(counts) <= _MAX_ROWS, "expected rows")
    gram = [0] * len(_UPPER)
    rhs = [0] * _RHS
    seen = set()
    s = 0
    for slot, body in assigned:
        _require(type(slot) is int and 0 <= slot < len(counts) and slot not in seen,
                 "unexpected or repeated slot")
        seen.add(slot)
        part, g, b = _read(body)
        _require(part.rows == counts[slot], "slot row count")
        target = max(s, part.exponent)
        left, right = target - s, target - part.exponent
        gram = [(x << (2 * left)) + (y << (2 * right)) for x, y in zip(gram, g, strict=True)]
        rhs = [(x << left) + (y << right) for x, y in zip(rhs, b, strict=True)]
        s = target
    _require(len(seen) == len(counts), "incomplete assignment")
    return _write(sum(counts), s, gram, rhs)


def verify_partition(reference: bytes, assigned: Iterable[tuple[int, bytes]],
                     expected_rows: Sequence[int]) -> bool:
    """Compare canonical aggregate bytes to a separately computed complete reference."""
    layout(reference)
    return merge(assigned, expected_rows) == reference


def round_once(body: bytes) -> tuple[np.ndarray, np.ndarray]:
    """Return the pooled 49x49 Gram and 49x10 target matrix in binary64."""
    part, gram, rhs = _read(body)
    g = np.empty((_DIM, _DIM), dtype=np.float64)
    for (i, j), x in zip(_UPPER, gram, strict=True):
        g[i, j] = g[j, i] = math.ldexp(float(x), -2 * part.exponent)
    b = np.array([math.ldexp(float(x), -part.exponent) for x in rhs], dtype=np.float64)
    return g, b.reshape(_DIM, _CLASSES)
