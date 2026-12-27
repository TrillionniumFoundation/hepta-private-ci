"""Membership is fixed on admission, independent of the eventual order of withdrawals."""
from hashlib import sha256
from struct import Struct

import numpy as np

from ..hidden_packed import codec as q
from ..hidden_stream import protocol as p

PART = Struct("!BBH")
RECEIPT = Struct("!dIIIIIII32s")
MAX_ROWS = 6076
SHIFT = 32
MEMBERS = tuple(range(4))
REMOVALS = (((10, 0),), tuple((t, 0) for t in range(11, 27)),
            tuple((t, 3) for t in range(10, 27)), ((10, 1), (10, 2)))


def assignment(seed, task, n, skew):
    if task < 10:
        return {4+p.owner(task): np.arange(n)}
    if n < 32 or task >= 27:
        raise ValueError("cannot allocate minimum support")
    weights = np.array([7 if skew else 1, 1, 1, 1])
    quot, rem = np.divmod((n-32)*weights, weights.sum())
    sizes = 8+quot
    sizes[np.argsort(-rem, kind="stable")[:n-sizes.sum()]] += 1
    shuffled = np.random.default_rng([seed, task, 23001]).permutation(n)
    return {i: np.sort(rows) for i, rows in enumerate(np.split(shuffled, np.cumsum(sizes)[:-1]))}


def owners(task):
    return (4+p.owner(task),) if task < 10 else MEMBERS


def schedule(reverse):
    active = []
    for group in p.batches(reverse):
        added = tuple((task, m) for task in group for m in owners(task))
        active.extend(added)
        yield tuple(active), added, ()
    for deleted in REMOVALS:
        active = [key for key in active if key not in deleted]
        yield tuple(active), (), deleted


def triangle(d, n):
    if not 1 <= n <= MAX_ROWS:
        raise ValueError("row count out of bounds")
    rows = min(d, n)
    return rows*d-rows*(rows-1)//2


def length(cfg, n):
    return 1+4*cfg.d+(triangle(cfg.d, n)*cfg.bits+7)//8


def expand(packet, cfg, n):
    if len(packet) != length(cfg, n):
        raise ValueError("bad compact packet")
    if n >= cfg.d:
        return packet
    offset = 1+4*cfg.d
    used = triangle(cfg.d, n)
    codes = np.full(cfg.n, 2**(cfg.bits-1)-1, dtype=np.uint16)
    codes[:used] = q.unpack(packet[offset:], used, cfg.bits)
    return packet[:offset]+q.pack(codes, cfg.bits)


def compact(packet, cfg, n):
    if len(packet) != cfg.task_bytes:
        raise ValueError("bad full packet")
    offset = 1+4*cfg.d
    used = triangle(cfg.d, n)
    values = q.unpack(packet[offset:], cfg.n, cfg.bits)[:used].astype(np.uint16)
    result = packet[:offset]+q.pack(values, cfg.bits)
    if expand(result, cfg, n) != packet:
        raise ArithmeticError("lost nonzero entries")
    return result


def contribution(packet, cfg, n):
    if not 8 <= n <= MAX_ROWS or len(packet) != length(cfg, n) or packet[0] >= 10:
        raise ValueError("invalid source")
    scale = np.frombuffer(packet, "<f4", cfg.d, 1).astype(float)
    if (not np.isfinite(scale).all() or (scale < 0).any()
            or scale.max() > np.sqrt(n)*(1+1e-5)):
        raise ValueError("invalid source scale")
    top = 2**(cfg.bits-1)-1
    codes = q.unpack(packet[1+4*cfg.d:], triangle(cfg.d, n), cfg.bits)
    rows = min(cfg.d, n)
    a = np.zeros((cfg.d, cfg.d))
    a[np.triu_indices(rows, m=cfg.d)] = (codes-top)/top
    a *= scale
    g = a.T @ a
    if np.abs(g).max() > 2*n:
        raise ValueError("source moment overflow")
    return np.rint(np.ldexp(g[np.triu_indices(cfg.d)], SHIFT)).astype(np.int64)


def weighted(values, n):
    if (values.dtype != np.dtype(np.int64) or not 1 <= n <= MAX_ROWS
            or values.max() > 2*n*2**SHIFT or values.min() < -2*n*2**SHIFT):
        raise ValueError("integer bound")
    denominator = 10*n
    quotient, remainder = np.divmod(values*3369, denominator)
    bump = (2*remainder > denominator) | ((2*remainder == denominator) & (quotient % 2 != 0))
    return quotient+bump


class State:
    def __init__(self, cfg):
        self.cfg = cfg
        self.cache = {}
        self.tasks = {}
        self.upper = np.zeros(cfg.n, np.int64)
        self.right = np.zeros((cfg.d, 10), np.int64)
        self.last = np.flatnonzero(np.triu_indices(cfg.d)[1] == cfg.d-1)

    def update(self, key, pair=None):
        task, member = key
        removed = pair is None
        if task not in range(27) or member not in owners(task) or (key in self.cache) != removed:
            raise PermissionError("incorrect or repeated participation")
        if removed and task < 10:
            raise PermissionError("reference fit must be invalidated")
        body, n = self.cache[key] if removed else pair
        g = contribution(body, self.cfg, n)
        label = body[0]
        if task in self.tasks:
            old, rows, existing = self.tasks[task]
            if existing != label:
                raise ValueError("mixed domain")
            before = weighted(old, rows)
        else:
            old, rows, before = np.zeros_like(g), 0, 0
        total = rows-n if removed else rows+n
        if not 0 <= total <= MAX_ROWS:
            raise ValueError("task size bound")
        value = old-g if removed else old+g
        if total:
            change = weighted(value, total)-before
            self.tasks[task] = value, total, label
        else:
            if value.any():
                raise ArithmeticError("last-source removal residue")
            change = -before
            del self.tasks[task]
        self.upper += change
        self.right[:, label] += change[self.last]
        if removed:
            del self.cache[key]
        else:
            self.cache[key] = body, n

    def solve(self):
        d = self.cfg.d
        i, j = np.triu_indices(d)
        g = np.empty((d, d))
        g[i, j] = g[j, i] = np.ldexp(self.upper.astype(float), -SHIFT)
        return np.linalg.solve(g+self.cfg.ridge*np.eye(d), np.ldexp(self.right.astype(float), -SHIFT))

    def checksum(self):
        state = sha256(self.upper.tobytes()+self.right.tobytes())
        for task, (g, n, label) in sorted(self.tasks.items()):
            state.update(PART.pack(task, label, n))
            state.update(g.tobytes())
        return state.digest()
