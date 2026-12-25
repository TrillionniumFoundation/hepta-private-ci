"""Subtree-specific, data-independent size envelopes and exact binary replay."""
from functools import lru_cache

import numpy as np

from ..selector import check
from ..compact.fields import D, N, deserialize, mean_table, serialize
from ..compact.version import HEADER
from .assignment import BITS, G, MAXIMUM, own_row


def subtree_sizes(n):
    sizes = [1] * n
    for i in range(n - 1, 0, -1):
        sizes[(i - 1)//2] += sizes[i]
    return sizes


SIZES = subtree_sizes(N)


@lru_cache(maxsize=None)
def max_width(n, groups):
    check(n >= 0 and groups >= 1, "subtree")
    if groups == 1:
        return (n * MAXIMUM).bit_length()
    return max((j * MAXIMUM).bit_length() + max_width(n - j, groups - 1)
               for j in range(n+1))


def size(i, down):
    check(0 < i < N, "edge")
    widths = G * BITS if down else max_width(SIZES[i], G)
    return HEADER.size + G * N.bit_length() // 8 + D * widths // 8


def cost():
    up = sum(size(i, False) for i in range(1, N))
    down = sum(size(i, True) for i in range(1, N))
    return dict(up=up, down=down, total=up + down, frames=2 * (N - 1))


def encode(token, step, i, down, table):
    payload = serialize(table, BITS, down)
    capacity = size(i, down)
    check(HEADER.size + len(payload) <= capacity, "padding capacity")
    header = HEADER.pack(b"G6", b"D" if down else b"U", token, N, step, len(payload))
    return (header + payload).ljust(capacity, b"\0"), capacity - len(header) - len(payload)


def decode(token, step, i, down, frame):
    check(len(frame) == size(i, down), "frame width")
    magic, role, key, n, seq, length = HEADER.unpack_from(frame)
    expected = b"D" if down else b"U"
    check((magic, role, key, n, seq) == (b"G6", expected, token, N, step), "wrong protocol")
    end = HEADER.size + length
    check(end <= len(frame) and not any(frame[end:]), "invalid padding")
    table = deserialize(frame[HEADER.size:end], BITS, G, down)
    check(table[:, 0].sum() == (N if down else SIZES[i]), "wrong subtree count")
    return table


def replay(p, groups, step):
    tree = [own_row(row, g) for row, g in zip(p, groups, strict=True)]
    charges = [0, 0]
    padding = [0, 0]
    def exchange(i, down, body):
        key = b"replay03"
        frame, extra = encode(key, step, i, down, body)
        charges[int(down)] += len(frame)
        padding[int(down)] += extra
        return decode(key, step, i, down, frame)
    for i in range(N-1, 0, -1):
        tree[(i-1)//2] += exchange(i, False, tree[i])
    tree[0] = mean_table(tree[0], BITS)
    for i in range(1, N):
        tree[i] = exchange(i, True, tree[(i-1)//2])
    check(np.all(np.stack(tree) == tree[0]) and charges == [cost()["up"], cost()["down"]],
          "unequal envelope")
    return tree[0], sum(padding)
