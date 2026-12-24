"""A parameter-count experiment. Only six sensor coordinates can be driven from outside."""

import struct
import numpy as np
from scipy.linalg import qr
import torch

from roll_cell import invert, run
from roll_har import Encoder, pool
from roll_native import native
from roll_write import weights, write, matrix

SIZE = 2048
MAGIC = b"RB01"
HEAD = struct.Struct("<4sBBBB")
SPEC = ((7, 16), (17, 16), (129, 6))
KEYS = ("embed", "out", "head")
KINDS = ("direct", "ordered", "pivot", "sensitive")
BITS = (8, 12, 16, 20, 24, 32, 64)


def bank():
    """Integer draws and dyadic arithmetic. No sensor windows shared between machines."""
    rng = np.random.Generator(np.random.PCG64(700332))

    def draw(t):
        return rng.integers(-32, 33, (SIZE, 4, t, 6), dtype=np.int32)

    offset = draw(1)
    amplitude = abs(draw(1))
    noise = draw(32)
    x = (48 * offset + amplitude * noise).astype(np.float32) / 1024
    return torch.from_numpy(x.reshape(SIZE, 128, 6))


def probes(dtype):
    return torch.cat([torch.zeros(1, 1, 6, dtype=dtype), torch.eye(6, dtype=dtype)[:, None]], 0)


def expose(teacher, x):
    step = run if x.dtype == torch.float64 else native
    b1 = step(teacher.embed(probes(x.dtype)))[0][:, 0]
    b2, hidden, features = [], [], []
    for block in x.split(128):
        p = step(teacher.embed(block))[0] / teacher.scale
        q = step(teacher.out(p))[0]
        hidden.append(p[:, 0])
        b2.append(q[:, 0])
        features.append(pool(q / teacher.scale))
    f = torch.cat(features)
    return (
        [b1.numpy(), torch.cat(b2).numpy(), teacher.head(f).numpy()],
        torch.cat(hidden).numpy(),
        f.numpy(),
    )


def select(observed, kind, extra):
    values, hidden, f = observed
    n2, n3 = 17 + extra, 129 + extra
    if kind == "ordered":
        return np.arange(n2), np.arange(n3)

    def mark(rows, metric=1):
        a = matrix(rows)
        # Normalize each predictor. This cannot change its column rank.
        a = a / np.linalg.norm(a, axis=0)
        order = qr((a * metric).T, pivoting=True, mode="economic", check_finite=True)[2]
        return order

    metric = 1.0
    if kind == "sensitive":
        d, _, _ = invert(values[1][:, None], limit=np.tanh(8), repair=True)
        metric = np.sqrt(np.min(1 - np.tanh(d[:, 0]) ** 2, axis=1, keepdims=True))
    i = mark(hidden, metric)
    j = mark(f)

    def chosen(order, rank):
        if not extra:
            return order[:rank]
        tail = np.sort(order[rank:])
        return np.r_[order[:rank], tail[np.arange(extra) * len(tail) // extra]]

    return chosen(i, 17), chosen(j, 129)


def pack_array(a, bits):
    if bits >= 32:
        return np.asarray(a, dtype="<f" + str(bits // 8)).tobytes()
    high = (1 << (bits - 1)) - 1
    scale = np.float32(np.max(abs(a)) / high)
    if scale == 0:
        scale = np.float32(1.0)
    signed = np.rint(a.astype(np.float64) / scale).clip(-high, high).astype(np.int64)
    code = signed.reshape(-1) + high
    buf = ((code[:, None] >> np.arange(bits)) & 1).astype(np.uint8)
    return struct.pack("<f", scale) + np.packbits(buf, bitorder="little").tobytes()


def pack(kind, bits, extra, teacher=None, observed=None):
    if kind == "direct":
        assert not extra
        values = [weights(getattr(teacher, k)) for k in KEYS]
        indices = b""
    else:
        i, j = select(observed, kind, extra)
        vals = observed[0]
        values = [vals[0], vals[1][i], vals[2][j]]
        indices = b"" if kind == "ordered" else np.asarray(np.r_[i, j], dtype="<u2").tobytes()
    header = HEAD.pack(MAGIC, KINDS.index(kind), bits, extra, 0)
    return header + indices + b"".join(pack_array(v, bits) for v in values)


def unpack(blob):
    magic, kind, bits, extra, flags = HEAD.unpack(blob[: HEAD.size])
    if magic != MAGIC or bits not in BITS or kind >= len(KINDS) or flags or (kind == 0 and extra):
        raise ValueError("bad version or mode")
    kind = KINDS[kind]
    pos = HEAD.size

    def take(n):
        nonlocal pos
        pos += n
        if pos > len(blob):
            raise ValueError("short packet")
        return memoryview(blob)[pos - n : pos]

    def ids(n):
        if kind in ("direct", "ordered"):
            return np.arange(n)
        rows = np.frombuffer(take(2 * n), dtype="<u2").astype(np.int64)
        if rows.max() >= SIZE or len(np.unique(rows)) != n:
            raise ValueError("bad row selection")
        return rows

    i, j = ids(17 + extra), ids(129 + extra)

    def array(n, m):
        if bits >= 32:
            a = np.frombuffer(take(n * m * (bits // 8)), dtype="<f" + str(bits // 8)).astype(
                np.float64
            )
        else:
            scale = struct.unpack("<f", take(4))[0]
            b = np.frombuffer(take((n * m * bits + 7) // 8), dtype=np.uint8)
            flat = np.unpackbits(b, bitorder="little")
            if scale <= 0 or flat[n * m * bits :].any():
                raise ValueError("bad scale or padding")
            a = flat[: n * m * bits].reshape(n * m, bits) @ (1 << np.arange(bits))
            if a.max() >= (1 << bits) - 1:
                raise ValueError("reserved code")
            a = (a - ((1 << (bits - 1)) - 1)) * scale
        if not np.isfinite(a).all():
            raise ValueError("nonfinite observation")
        return a.reshape(n, m)

    values = [array(7, 16), array(len(i), 16), array(len(j), 6)]
    if pos != len(blob):
        raise ValueError("trailing payload")
    return kind, bits, i, j, values


@torch.no_grad()
def decode(blob, x):
    kind, bits, i, j, vals = unpack(blob)
    net = Encoder("roll")
    step = native
    if bits == 64:
        net.double()
        x = x.double()
        step = run
    if kind == "direct":
        for key, v in zip(KEYS, vals):
            write(getattr(net, key), v)
        return net, [], []
    cond, clipped = [], []

    def solve(layer, design, y, hidden):
        if hidden:
            y, _, proj = invert(y[:, None], limit=np.tanh(15 if bits == 64 else 8), repair=True)
            y = y[:, 0]
            clipped.append(proj)
        a = matrix(design.numpy())
        w, _, rank, s = np.linalg.lstsq(a, y, rcond=None)
        if rank != len(w):
            raise ArithmeticError("rank deficient")
        cond.append(float(s[0] / s[-1]))
        write(layer, w)

    solve(net.embed, probes(x.dtype)[:, 0], vals[0], True)
    p = step(net.embed(x[i, :1]))[0] / net.scale
    solve(net.out, p[:, 0], vals[1], True)
    p = step(net.embed(x[j]))[0] / net.scale
    q = step(net.out(p))[0] / net.scale
    solve(net.head, pool(q), vals[2], False)
    return net, cond, clipped
