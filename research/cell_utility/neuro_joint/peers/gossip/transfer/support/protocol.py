"""A conditional representation that preserves full-width integer statistics."""
from typing import NamedTuple

import numpy as np

from ..compact.fields import D, INDEX, N, SLOTS, pack, unpack
from ..compact.version import HEADER
from ..overlap.schema import (RULES, SIZES, assign, count_bytes, design, histogram, histogram_bytes)
from ..selector import check


R, UP, DOWN = 6, 255, 511
PATTERNS = 1 << R
DEFAULT = 32768 / 65535
DEFAULT_UP = int(np.rint(DEFAULT * UP))
DEFAULT_DOWN = (2 * DEFAULT_UP * DOWN + UP) // (2*UP)
KEEP = (SLOTS >> 5) == ((SLOTS >> 3) & 1)
OMIT = ~KEEP
SUPPORT = sum(1 << int(i) for i in np.flatnonzero(KEEP))
BLOCKS = {"previous": tuple(range(2412290, 2412322)), "fresh": tuple(range(2412322, 2412354))}
DRAWS = tuple((rule, seed, None) for seeds in BLOCKS.values() for seed in seeds for rule in RULES)
FAULTS = ("default", "leaf", "bad_prior", "missing")
SCHEDULE = DRAWS + tuple(("plain", BLOCKS["fresh"][0], key) for key in FAULTS)


class State(NamedTuple):
    counts: np.ndarray
    values: np.ndarray
    wide: bool


def support(bins):
    check(bins.ndim == 1 and len(bins) and ((bins >= 0) & (bins < len(INDEX))).all(), "bins")
    mapped = INDEX[bins]
    check((mapped >= 0).all(), "unreachable fit slot")
    return sum(1 << int(i) for i in np.unique(mapped))


def eligible(p, witness):
    check(p.shape == (D,) and ((0 <= p) & (p <= 1)).all() and
          np.array_equal(np.rint(p * 65535) / 65535, p), "native prior")
    if witness is None:
        return False
    check(type(witness) is int and 0 < witness < 1 << D, "invalid witness")
    return witness & ~SUPPORT == 0 and bool((p[OMIT] == DEFAULT).all())


def contribution(p, witness, index, force=False):
    small = eligible(p, witness)
    check(0 <= index < PATTERNS, "pattern")
    counts = np.zeros(PATTERNS, dtype=np.int64)
    counts[index] = 1
    q = np.rint(p * UP).astype(np.int64)
    return State(counts, design(R)[index, :, None] * q, force or not small)


def merge(left, right):
    return State(left.counts + right.counts, left.values + right.values, left.wide or right.wide)


def broadcast(total):
    mass = (total.counts @ design(R))[:, None]
    denom = np.maximum(1, mass * UP)
    values = (2 * total.values * DOWN + denom) // (2 * denom)
    return State(total.counts, values, total.wide)


def without_self(own, root):
    check((root.counts >= own.counts).all() and (root.wide or not own.wide), "invalid receipt")
    mass = (root.counts @ design(R))[:, None]
    sums = (root.values * mass * UP - own.values * DOWN) / (UP * DOWN)
    return root.counts - own.counts, sums


def width(i, down):
    return DOWN.bit_length() if down else (SIZES[i] * UP).bit_length()


def length(i, down, wide):
    check(0 < i < N, "edge")
    m = N if down else SIZES[i]
    slots = D if wide else int(KEEP.sum())
    return HEADER.size + count_bytes(m, PATTERNS) + (R+1)*slots*width(i, down)//8


def defaults(counts, down):
    masses = counts @ design(R)
    return ((masses > 0) * DEFAULT_DOWN if down else masses * DEFAULT_UP)[:, None]


def validate(i, down, state):
    counts, matrix, wide = state
    check(counts.shape == (PATTERNS,) and counts.sum() == (N if down else SIZES[i]) and
          (counts >= 0).all() and matrix.shape == (R+1, D), "invalid aggregate")
    masses = counts @ design(R)
    bounds = ((masses > 0) * DOWN if down else masses * UP)[:, None]
    check((matrix >= 0).all() and (matrix <= bounds).all(), "invalid prior values")
    if not down:
        rest = matrix[0] - matrix
        check((rest >= 0).all() and (rest <= bounds[0] - bounds).all(), "negative complement")
    if not wide:
        check((matrix[:, OMIT] == defaults(counts, down)).all(), "invalid omission")


def encode(token, step, i, down, state):
    validate(i, down, state)
    counts, matrix, wide = state
    columns = matrix if wide else matrix[:, KEEP]
    body = histogram_bytes(counts) + pack(columns.ravel(), width(i, down))
    magic = b"W9" if wide else b"S9"
    header = HEADER.pack(magic, b"D" if down else b"U", token, N, step, len(body))
    check(len(header) + len(body) == length(i, down, wide), "payload size")
    return header + body


def parse(token, step, i, down, header):
    check(len(header) == HEADER.size, "short header")
    magic, role, key, n, seq, count = HEADER.unpack(header)
    check(magic in (b"W9", b"S9") and (role, key, n, seq) ==
          (b"D" if down else b"U", token, N, step), "stale or invalid frame")
    wide = magic == b"W9"
    check(count + HEADER.size == length(i, down, wide), "declared size")
    return count, wide


def decode(token, step, i, down, raw):
    length_, wide = parse(token, step, i, down, raw[:HEADER.size])
    check(len(raw) == HEADER.size + length_, "truncated or trailing bytes")
    m = N if down else SIZES[i]
    end = HEADER.size + count_bytes(m, PATTERNS)
    counts = histogram(raw[HEADER.size:end], m, PATTERNS)
    values = unpack(raw[end:], width(i, down)).reshape(R+1, -1)
    if not wide:
        full = np.empty((R+1, D), dtype=np.int64)
        full[:, KEEP] = values
        full[:, OMIT] = defaults(counts, down)
        values = full
    result = State(counts, values, wide)
    validate(i, down, result)
    return result


def replay(p, witnesses, labels, step, force=False):
    tree = [contribution(row, w, k, force) for row, w, k in zip(p, witnesses, labels, strict=True)]
    bill = dict(up=0, down=0, wide_up=0, wide_down=0, frames=0)
    def exchange(i, down, state):
        raw = encode(b"replay05", step, i, down, state)
        kind = "down" if down else "up"
        bill[kind] += len(raw)
        bill["wide_" + kind] += int(state.wide)
        bill["frames"] += 1
        restored = decode(b"replay05", step, i, down, raw)
        check(all(np.array_equal(x, y) for x, y in zip(restored, state, strict=True)), "wire mismatch")
        return restored
    for i in range(N-1, 0, -1):
        parent = (i-1)//2
        tree[parent] = merge(tree[parent], exchange(i, False, tree[i]))
    tree[0] = broadcast(tree[0])
    for i in range(1, N):
        tree[i] = exchange(i, True, tree[(i-1)//2])
    bill["total"] = bill["up"] + bill["down"]
    return tree[0], bill


def synthetic(i, case):
    check(case in FAULTS, "fault case")
    rng = np.random.default_rng(8750 + i)
    p = np.full(D, DEFAULT)
    p[KEEP] = np.rint(rng.random(int(KEEP.sum())) * 65535) / 65535
    witness = SUPPORT
    if case == "leaf" and i == N-1:
        witness |= 1 << int(np.flatnonzero(OMIT)[0])
    if case == "bad_prior" and i == N-1:
        p[np.flatnonzero(OMIT)[0]] = 16384 / 65535
    if case == "missing":
        witness = None
    # Validation and future queries deliberately include every omitted slot.
    return (p, (rng.random(D) - p) / D, np.full(D, 1/D)), witness
