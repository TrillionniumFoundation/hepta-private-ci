"""Numerical, single-process wire replay. A dictionary identifier is not authentication."""
from hashlib import sha256
import struct
import numpy as np

HEADER = struct.Struct("<4s32sBBHHII")
MODES = ("row", "source", "task", "both")


def check(value):
    if not value:
        raise ValueError("invalid normalized contribution")


def dictionary(manifest, u):
    return sha256(bytes.fromhex(manifest) + u.astype("<f8").tobytes()).digest()


def design(x, u):
    a = x.astype(float)
    return np.column_stack([a, np.maximum(a@u, 0)])


def within(groups, balanced):
    _, inv, count = np.unique(groups, return_inverse=True, return_counts=True)
    if balanced:
        return 1/(len(count)*count[inv]), len(count)
    return np.full(len(groups), 1/len(groups)), len(count)


def packet(key, teacher, a, y, groups, balanced):
    check(teacher in (0, 1, 2) and len(a) == len(y) == len(groups) > 0)
    check(len(key) == 32 and np.all(a[:, 64] == 1))
    n, d = a.shape
    q = y.shape[1]
    weights, tasks = within(groups, balanced)
    weighted = a.T*weights
    g, b = weighted@a, weighted@y
    raw = np.concatenate([g[np.triu_indices(d)], b.ravel()]).astype("<f8")
    return HEADER.pack(b"AG01", key, teacher, int(balanced), d, q, n, tasks)+raw.tobytes()


def parse(msg, key, d, q, balanced):
    check(len(msg) == HEADER.size+8*(d*(d+1)//2+d*q))
    magic, ident, t, b, width, output, n, tasks = HEADER.unpack_from(msg)
    check((magic, ident, b, width, output) == (b"AG01", key, int(balanced), d, q))
    check(0 < tasks <= n and t in (0,1,2))
    values = np.frombuffer(msg, dtype="<f8", offset=HEADER.size)
    check(np.isfinite(values).all() and values.min() >= 0 and values.max() <= 1+1e-10)
    gram = np.empty((d,d))
    i, j = np.triu_indices(d)
    gram[i,j] = gram[j,i] = values[:len(i)]
    rhs = values[len(i):].reshape(d,q)
    check(abs(gram[64,64]-1)<1e-10 and np.allclose(rhs.sum(axis=1), gram[:,64],
                                                     rtol=0, atol=1e-10))
    return t, (n, tasks, gram, rhs)


def masses(sizes, mode):
    check(mode in MODES and set(sizes) in ({0,1}, {0,1,2}))
    n = sum(sizes.values())
    if mode in ("both", "source"):
        if 2 in sizes:
            return {0: n/4, 1: n/4, 2: n/2}
        return {0: n/2, 1: n/2}
    return sizes


def receive(messages, key, u, q, mode, expected):
    d = sum(u.shape)
    rows = {}
    for msg in messages:
        t, record = parse(msg, key, d, q, mode in ("both", "task"))
        check(t not in rows)
        rows[t] = record
    check(set(rows) == set(expected))
    alpha = masses({t: rows[t][0] for t in sorted(rows)}, mode)
    g, b = 4*np.eye(d), np.zeros((d,q))
    for t, w in alpha.items():
        g += w*rows[t][2]
        b += w*rows[t][3]
    v = np.linalg.solve(g,b)
    return [v[:len(u)].copy(), u, v[len(u):].copy()]


def dispatch(data, u, key, balanced):
    result = []
    for t in range(3):
        keep = data.teacher == t
        a = design(data.x[keep], u)
        y = np.eye(data.actions)[data.y[keep]]
        result.append(packet(key, t, a, y, data.group[keep], balanced))
    return result
