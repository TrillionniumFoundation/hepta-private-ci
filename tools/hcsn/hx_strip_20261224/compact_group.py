"""Fold HIA planes before writing to disk. All operations below use only summaries."""

from dataclasses import dataclass, replace
import struct
import numpy as np
import torch

HEADER = struct.Struct("<4sBBBB32s21s")
MAGIC = b"HGM1"
N_KEYS = 168


def scales(values):
    exps = []
    for x in values:
        if not (2.0**-30 <= x <= 2.0**30):
            raise ValueError("scale range")
        k = int(np.log2(x))
        if x != 2.0**k:
            raise ValueError("non-dyadic scale")
        exps.append(k)
    return tuple(exps)


def encode_int(v, k):
    raw = v.astype("<u8", copy=False).view(np.uint8).reshape(-1, 8)
    digits = np.unpackbits(raw, axis=1, bitorder="little")[:, :k]
    return np.packbits(digits.ravel(), bitorder="little").tobytes()


def decode_int(data, n, k):
    b = np.frombuffer(data, dtype=np.uint8)
    u = np.unpackbits(b, bitorder="little")
    if u.size < n * k or u[n * k :].any():
        raise ValueError("truncated or noncanonical integer block")
    bits = np.zeros((n, 64), np.uint8)
    bits[:, :k] = u[: n * k].reshape(n, k)
    return np.packbits(bits, axis=1, bitorder="little").view("<i8").ravel()


def layout(a, b, bits, keys):
    if not (1 <= a <= 36 and 1 <= b <= 36 and bits in (8, 12, 16) and 0 < keys < 1 << N_KEYS):
        raise ValueError("invalid dimensions, grid or group bitmap")
    d = a + b
    peak = (1 << bits) - 1
    n = 48 * keys.bit_count()
    return ((d, n * peak), (d * (d + 1) // 2, n * peak**2), (a * b, 6 * n * peak**2))


@dataclass(frozen=True)
class Compact:
    a: int
    b: int
    bits: int
    context: bytes
    keys: int
    exps: tuple
    values: tuple

    def __post_init__(self):
        if (
            len(self.context) != 32
            or len(self.exps) != self.a + self.b
            or any(type(k) is not int or abs(k) > 30 for k in self.exps)
        ):
            raise ValueError("invalid feature context or scale")
        for (n, peak), v in zip(
            layout(self.a, self.b, self.bits, self.keys), self.values, strict=True
        ):
            if v.dtype != np.int64 or v.shape != (n,) or v.min() < 0 or v.max() > peak:
                raise ValueError("invalid folded values")
            v.setflags(write=False)

    def encode(self, packed=True):
        header = HEADER.pack(
            MAGIC,
            self.a,
            self.b,
            self.bits,
            int(packed),
            self.context,
            self.keys.to_bytes(21, "little"),
        )
        if packed:
            body = b"".join(
                encode_int(v, peak.bit_length())
                for v, (_, peak) in zip(
                    self.values, layout(self.a, self.b, self.bits, self.keys), strict=True
                )
            )
        else:
            body = b"".join(
                v.astype("<u4" if self.bits == 8 else "<u8").tobytes() for v in self.values
            )
        return header + np.array(self.exps, dtype=np.int8).tobytes() + body

    @classmethod
    def decode(cls, data):
        if len(data) < HEADER.size:
            raise ValueError("truncated header")
        version, a, b, bits, packed, context, mask = HEADER.unpack_from(data)
        keys = int.from_bytes(mask, "little")
        shape = layout(a, b, bits, keys)
        if version != MAGIC or packed not in (0, 1) or len(data) < HEADER.size + a + b:
            raise ValueError("record version or grid")
        p = HEADER.size + a + b
        exps = tuple(np.frombuffer(data[HEADER.size : p], dtype=np.int8).tolist())
        values = []
        for n, peak in shape:
            k = peak.bit_length()
            size = (n * k + 7) // 8 if packed else n * (4 if bits == 8 else 8)
            if p + size > len(data):
                raise ValueError("truncated record")
            q = data[p : p + size]
            v = (
                decode_int(q, n, k)
                if packed
                else np.frombuffer(q, dtype="<u4" if bits == 8 else "<u8").astype(np.int64)
            )
            values.append(v)
            p += size
        if p != len(data):
            raise ValueError("trailing bytes")
        return cls(a, b, bits, context, keys, exps, tuple(values))

    def combine(self, other, subtract=False):
        def identity(v):
            return (v.a, v.b, v.bits, v.context, v.exps)

        if identity(self) != identity(other):
            raise ValueError("different feature versions")
        if subtract:
            if self.keys & other.keys != other.keys or self.keys == other.keys:
                raise ValueError("missing partition or empty result")
        elif self.keys & other.keys:
            raise ValueError("duplicate group")
        sign = -1 if subtract else 1
        return replace(
            self,
            keys=self.keys ^ other.keys,
            values=tuple(x + sign * y for x, y in zip(self.values, other.values, strict=True)),
        )

    def matrices(self):
        a, d = self.a, self.a + self.b
        n = 48 * self.keys.bit_count()
        s, m, h = [torch.from_numpy(v.copy()).double() for v in self.values]
        scale = torch.tensor([2.0**e for e in self.exps], dtype=torch.double)
        r = torch.empty(d, d, dtype=torch.double)
        i, j = torch.triu_indices(d, d)
        r[i, j] = r[j, i] = m
        mu = (s / n - (1 << (self.bits - 1))) * scale
        cov = (r / n - torch.outer(s / n, s / n)) * torch.outer(scale, scale)
        C = (6 * r[:a, a:] - h.reshape(a, -1)) / (6 * n) * torch.outer(scale[:a], scale[a:])
        A, B = cov[:a, :a].clone(), cov[a:, a:].clone()
        for z in (A, B):
            penalty = 0.1 * z.diag().mean()
            if not penalty > 0:
                raise ValueError("zero variance")
            z.diagonal().add_(penalty)
        return mu[:a], mu[a:], A, B, C


def from_planes(record, bits, grid, context):
    # Reconstruct integer totals for the original feature layout, never the samples.
    d = len(record.grid)
    a = record.a
    b = d - a
    if bits not in (8, 12, 16) or len(grid) * (1 if bits == 8 else 2) != d:
        raise ValueError("incompatible planes")
    if bits > 8 and (a % 2 or b % 2):
        raise ValueError("incomplete channels")
    if any(k >= N_KEYS for k in record.keys):
        raise ValueError("unexpected group")
    want = grid if bits == 8 else grid[: a // 2] * 2 + grid[a // 2 :] * 2
    if tuple(want) != record.grid:
        raise ValueError("plane layout")
    mask = sum(1 << i for i in record.keys)
    w = record.words.astype(np.int64)
    s = w[:d]
    stop = d + d * (d + 1) // 2
    r = np.empty((d, d), np.int64)
    i, j = np.triu_indices(d)
    r[i, j] = r[j, i] = w[d:stop]
    h = w[stop:].reshape(a, b)
    if bits > 8:
        # Sparse integer lifting matrices map [low, high] back to a single view.
        a, b = a // 2, b // 2

        def lift(n):
            I = np.eye(n, dtype=np.int64)
            return np.hstack((I, I << (bits // 2)))

        u, v = lift(a), lift(b)
        T = np.zeros((a + b, d), np.int64)
        T[:a, : 2 * a] = u
        T[a:, 2 * a :] = v
        s = T @ s
        r = T @ r @ T.T
        h = u @ h @ v.T
    return Compact(
        a, b, bits, context, mask, scales(grid), (s, r[np.triu_indices(a + b)], h.ravel())
    )


def bad_inputs():
    x = Compact(1, 1, 8, bytes(32), 1, (0, 0), tuple(np.full(n, 12, np.int64) for n in (2, 3, 1)))
    a = x.encode()
    both = x.combine(replace(x, keys=2))
    excessive = replace(x, values=tuple(z * 100 for z in x.values))
    failing = [
        lambda: x.combine(x),
        lambda: x.combine(replace(x, keys=2), True),
        lambda: x.combine(x, True),
        lambda: both.combine(excessive, True),
        lambda: x.combine(replace(x, keys=2, context=bytes([1]) * 32)),
        lambda: x.combine(replace(x, keys=2, exps=(1, 0))),
        lambda: replace(x, keys=1 << 168),
        lambda: replace(x, exps=(0, -31)),
        lambda: replace(x, values=tuple(z * 1000000 for z in x.values)),
        lambda: scales([0.7]),
        lambda: Compact.decode(a[:-1]),
        lambda: Compact.decode(a + b"X"),
        lambda: Compact.decode(b"XXXX" + a[4:]),
        lambda: Compact.decode(a[:30]),
    ]
    for fn in failing:
        try:
            fn()
        except ValueError:
            pass
        else:
            raise AssertionError("accepted invalid record")
    return len(failing)
