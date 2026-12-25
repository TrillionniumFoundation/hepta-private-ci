"""A common integer-only split rule, with no label, trial or source fields."""
from struct import Struct

import numpy as np

from ..selector import K, check


HEADER = Struct("<2sc8sHHI")
WIDTH = 1 + 2 * K
FIRST, SECOND = slice(1, K + 1), slice(K + 1, WIDTH)
MAX_N = 32768


def quantize(p, bits):
    check(bits in (8, 16) and p.ndim == 2 and p.shape[1] == K, "precision or shape")
    check(((0 <= p) & (p <= 1)).all() and np.array_equal(p, np.rint(p * 65535) / 65535),
          "expected uint16 priors")
    return np.rint(p * (2**bits - 1)).astype(np.int64)


def contributions(q):
    return np.column_stack((np.ones(len(q), dtype=np.int64), q, q * q))


def dispersion(a):
    return a[..., :1] * a[..., SECOND] - a[..., FIRST]**2


def split(q, limit, reduce):
    """q contains one local row per process, or all rows in the serial replay."""
    check(q.ndim == 2 and q.shape[1] == K and q.dtype == np.int64 and
          1 <= len(q) <= MAX_N and 1 <= limit <= 16 and
          ((q >= 0) & (q <= 65535)).all(), "split request")
    rows = contributions(q)
    totals = np.empty((limit, WIDTH), dtype=np.int64)
    totals[0] = reduce(0, rows)
    check(1 <= totals[0, 0] <= MAX_N, "empty or oversized cohort")
    membership = np.zeros(len(q), dtype=np.int64)
    size = 1
    while size < limit:
        cells = dispersion(totals[:size])
        group, column = divmod(int(cells.argmax()), K)
        if cells[group, column] == 0:
            break
        parent = totals[group]
        inside = membership == group
        left = inside & (q[:, column] * parent[0] <= parent[FIRST][column])
        lower = reduce(size, rows * left[:, None])
        check(0 < lower[0] < parent[0], "empty child")
        totals[size] = parent - lower
        totals[group] = lower
        membership[inside & ~left] = size
        size += 1
    return totals[:size].copy(), membership


def candidates(totals, my_group, q, bits):
    """Remove the local row, then provide counts, means and coordinate radii."""
    others = totals.copy()
    others[my_group] -= contributions(q[None, :])[0]
    check((others >= 0).all(), "inconsistent self")
    others = others[others[:, 0] != 0]
    m = others[:, 0]
    denom = m[:, None] * (2**bits - 1)
    mu = others[:, FIRST] / denom
    # Order matters. m*T - S^2 is exact in int64. Multiply by (m-1) in float.
    radius = np.sqrt(dispersion(others) * (m[:, None] - 1.)) / denom
    if bits == 8:
        radius += .5 / 255.
    return m, mu, np.minimum(1., radius)


def octets(x):
    return (int(x).bit_length() + 7) // 8


class Codec:
    """Byte-aligned integer widths sized for every member in this cohort."""

    def __init__(self, n, bits, token):
        check(1 <= n <= MAX_N and bits in (8, 16) and len(token) == 8, "codec parameters")
        self.n, self.bits, self.token = n, bits, token
        self.magic = b"S8" if bits == 8 else b"SH"
        self.q = 2**bits - 1
        self.widths = octets(n), octets(n * self.q), octets(n * self.q**2)
        self.payload = self.widths[0] + K * sum(self.widths[1:])
        self.frame = HEADER.size + self.payload

    def validate(self, row):
        check(row.shape == (WIDTH,) and row.dtype == np.int64 and
              0 <= row[0] <= self.n and (row >= 0).all() and
              (row[FIRST] <= row[0] * self.q).all() and
              (row[SECOND] <= row[FIRST] * self.q).all() and
              (dispersion(row) >= 0).all(), "invalid aggregate")

    def header(self, op, step):
        check(op in (b"U", b"D") and 0 <= step < 16, "phase")
        return HEADER.pack(self.magic, op, self.token, self.n, step, self.payload)

    def pack(self, row, op, step):
        self.validate(row)
        def column(v, width):
            return v.astype("<i8", copy=False).view(np.uint8).reshape(K, 8)[:, :width].tobytes()
        a, b, c = self.widths
        return (self.header(op, step) + int(row[0]).to_bytes(a, "little") +
                column(row[FIRST], b) + column(row[SECOND], c))

    def unpack(self, raw, op, step):
        check(len(raw) == self.frame and raw[:HEADER.size] == self.header(op, step), "wrong frame")
        a, b, c = self.widths
        result = np.zeros(WIDTH, dtype="<i8")
        body = raw[HEADER.size:]
        result[0] = int.from_bytes(body[:a], "little")
        def fill(target, data, width):
            block = target.view(np.uint8).reshape(K, 8)
            block[:, :width] = np.frombuffer(data, dtype=np.uint8).reshape(K, width)
        fill(result[FIRST], body[a:a + K*b], b)
        fill(result[SECOND], body[a + K*b:], c)
        result = result.astype(np.int64, copy=False)
        self.validate(result)
        return result


class Replay:
    """Serialize every directed tree message, with one logical actor per row."""

    def __init__(self, n, bits):
        self.codec = Codec(n, bits, b"replay01")
        self.frames = self.written = self.steps = 0

    def exchange(self, row, op, step):
        raw = self.codec.pack(row, op, step)
        self.written += len(raw)
        self.frames += 1
        return self.codec.unpack(raw, op, step)

    def __call__(self, step, local):
        n = self.codec.n
        check(step == self.steps and local.shape == (n, WIDTH), "replay batch")
        self.steps += 1
        tree = local.copy()
        for i in range(n - 1, 0, -1):
            tree[(i - 1) // 2] += self.exchange(tree[i], b"U", step)
        for i in range(1, n):
            tree[i] = self.exchange(tree[(i - 1) // 2], b"D", step)
        check(np.all(tree == local.sum(axis=0)), "broadcast disagreement")
        return tree[0]

    def report(self):
        n = self.codec.n
        check(self.frames == 2 * (n - 1) * self.steps and
              self.written == self.frames * self.codec.frame, "wire accounting")
        return dict(bytes=self.written, frame_size=self.codec.frame, frames=self.frames,
                    groups=self.steps, critical_hops=2 * (n.bit_length() - 1) * self.steps,
                    widths=self.codec.widths)
