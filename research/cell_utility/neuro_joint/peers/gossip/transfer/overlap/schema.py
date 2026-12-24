"""Public overlapping assignments and bounded binary tree frames."""
from functools import lru_cache
from math import comb

import numpy as np

from ..compact.fields import D, N, pack, unpack
from ..compact.version import HEADER
from ..projection.assignment import SEEDS
from ..projection.equal import SIZES, cost
from ..selector import check


RULES = ("folded", "plain", "iid")
SETTINGS = (4, 6)
SCHEDULE = tuple((rule, r, seed) for seed in SEEDS for r in SETTINGS for rule in RULES)
BUDGET = cost()["total"]


@lru_cache(maxsize=16)
def projection(r, seed):
    rng = np.random.default_rng(seed)
    first, offsets = rng.standard_normal((3, D)), rng.uniform(0, 2, 3)
    more, extra = rng.standard_normal((r-3, D)), rng.uniform(0, 2, r-3)
    return np.vstack((first, more)), np.concatenate((offsets, extra))


@lru_cache(maxsize=16)
def random_patterns(r, seed):
    return np.random.default_rng(seed).integers(1 << r, size=N)


def assign(rule, r, seed, position, p):
    check(rule in RULES and r in SETTINGS and 0 <= position < N, "public rule")
    if rule == "iid":
        return int(random_patterns(r, seed)[position])
    matrix, offset = projection(r, seed)
    values = matrix @ (p - .5)
    vote = (np.floor((values + offset)/2).astype(int) % 2 if rule == "folded" else values >= 0)
    return int(vote @ (1 << np.arange(r)))


@lru_cache(maxsize=2)
def design(r):
    binary = (np.arange(1 << r)[:, None] >> np.arange(r)) & 1
    return np.column_stack((np.ones(1 << r, dtype=int), binary))


def count_bytes(total, bins):
    return ((comb(total + bins - 1, bins - 1) - 1).bit_length() + 7) // 8


def histogram_bytes(histogram):
    """Rank the positions of the separators in colexicographic order."""
    check(histogram.dtype == np.int64 and (histogram >= 0).all(), "negative count")
    total, bins = int(histogram.sum()), len(histogram)
    rank = sum(comb(int(x) + k, k+1) for k, x in enumerate(np.cumsum(histogram)[:-1]))
    return rank.to_bytes(count_bytes(total, bins), "little")


def histogram(raw, total, bins):
    rank = int.from_bytes(raw, "little")
    check(len(raw) == count_bytes(total, bins) and rank < comb(total+bins-1, bins-1), "composition")
    last = total + bins - 1
    gaps = np.zeros(bins, dtype=np.int64)
    for k in range(bins-1, 0, -1):
        pos = last - 1
        while comb(pos, k) > rank:
            pos -= 1
        rank -= comb(pos, k)
        gaps[k] = last - pos - 1
        last = pos
    gaps[0] = last
    check(rank == 0 and gaps.sum() == total, "unrank")
    return gaps


def maximum(r):
    return (1 << (10-r)) - 1


def contribution(p, r, index):
    check(0 <= index < (1 << r) and p.shape == (D,) and ((p >= 0) & (p <= 1)).all(), "prior")
    count = np.zeros(1 << r, dtype=np.int64)
    count[index] = 1
    q = np.rint(p * maximum(r)).astype(np.int64)
    return count, design(r)[index, :, None] * q


def broadcast(total, r):
    h, sums = total
    counts = h @ design(r)
    check(counts[0] == N, "incomplete reduction")
    return h, (sums + counts[:, None]//2) // np.maximum(1, counts[:, None])


def without_self(own, table, r):
    hist, means = table
    check((hist >= own[0]).all(), "missing member")
    scale = (hist @ design(r))[:, None]
    return hist - own[0], (means * scale - own[1]) / maximum(r)


def field_bits(r, count, down):
    return (10 - r) if down else (maximum(r) * count).bit_length()


def unpadded(r, i, down):
    m = N if down else SIZES[i]
    return HEADER.size + count_bytes(m, 1 << r) + (r+1) * D * field_bits(r, m, down) // 8


@lru_cache(maxsize=2)
def charges(r):
    frames = [unpadded(r, i, down) for down in (False, True) for i in range(1, N)]
    extra = BUDGET - sum(frames)
    check(extra >= 0, "wire budget")
    add, rest = divmod(extra, len(frames))
    paid = tuple(v + add + int(k < rest) for k, v in enumerate(frames))
    return paid, dict(unpadded=sum(frames), padding=extra, up=sum(paid[:N-1]),
                      down=sum(paid[N-1:]), frames=len(paid), total=sum(paid))


def size(r, i, down):
    check(0 < i < N, "edge")
    return charges(r)[0][int(down)*(N-1) + i-1]


def validate(r, i, down, h, matrix):
    check(len(h) == 1 << r and matrix.shape == (r+1, D) and (h >= 0).all() and
          h.sum() == (N if down else SIZES[i]), "aggregate shape")
    mass = h @ design(r)
    limit = (np.minimum(1, mass) if down else mass) * maximum(r)
    check((matrix >= 0).all() and (matrix <= limit[:, None]).all(), "column bounds")
    if not down:
        other = matrix[0] - matrix
        check((other >= 0).all() and (other <= (limit[0] - limit)[:, None]).all(), "complement")


def encode(token, step, i, down, table):
    r = SCHEDULE[step][1]
    h, matrix = table
    validate(r, i, down, h, matrix)
    bits = field_bits(r, SIZES[i], down)
    payload = histogram_bytes(h) + pack(matrix.ravel(), bits)
    header = HEADER.pack(b"OR", b"D" if down else b"U", token, N, step, len(payload))
    check(len(header) + len(payload) == unpadded(r, i, down), "frame size")
    return (header + payload).ljust(size(r, i, down), b"\0")


def decode(token, step, i, down, frame):
    r = SCHEDULE[step][1]
    check(len(frame) == size(r, i, down), "frame length")
    magic, role, key, cohort, seq, length = HEADER.unpack_from(frame)
    check((magic, role, key, cohort, seq) == (b"OR", b"D" if down else b"U", token, N, step),
          "wrong protocol")
    end = HEADER.size + length
    check(end == unpadded(r, i, down) and not any(frame[end:]), "padding")
    m, bins = (N if down else SIZES[i]), 1 << r
    stop = HEADER.size + count_bytes(m, bins)
    h = histogram(frame[HEADER.size:stop], m, bins)
    matrix = unpack(frame[stop:end], field_bits(r, m, down)).reshape(r+1, D)
    validate(r, i, down, h, matrix)
    return h, matrix


def merge(left, right):
    return left[0] + right[0], left[1] + right[1]


def replay(p, indices, step):
    r = SCHEDULE[step][1]
    tree = [contribution(row, r, k) for row, k in zip(p, indices, strict=True)]
    bill = 0
    def exchange(i, down, data):
        nonlocal bill
        frame = encode(b"replay04", step, i, down, data)
        bill += len(frame)
        return decode(b"replay04", step, i, down, frame)
    for i in range(N-1, 0, -1):
        parent = (i-1)//2
        tree[parent] = merge(tree[parent], exchange(i, False, tree[i]))
    tree[0] = broadcast(tree[0], r)
    for i in range(1, N):
        tree[i] = exchange(i, True, tree[(i-1)//2])
    check(bill == BUDGET and all(np.array_equal(a, tree[0][0]) and np.array_equal(b, tree[0][1])
                                 for a, b in tree), "tree agreement")
    return tree[0]
