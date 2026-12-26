"""Fixed source slots, fixed support basis. Checksums detect drift, not authorization."""
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from struct import Struct
import zlib

import numpy as np
from scipy import sparse

MAX_ROWS = 15000
SLOTS = 16
SIZE = 32
ROW, MOMENT, DROP = b"BIT1", b"AGG1", b"DEL1"
HEADER = Struct("<4s32sHHHHHH")
ACK = Struct("<I32s")
U16 = np.dtype("<u2")


def digest(data):
    return sha256(data).digest()


def unzip(payload, expected):
    reader = zlib.decompressobj()
    try:
        output = reader.decompress(payload, expected+1)
    except zlib.error as exc:
        raise ValueError("bad compressed source") from exc
    if len(output) != expected or not reader.eof or reader.unused_data or reader.unconsumed_tail:
        raise ValueError("wrong compressed size")
    return output


@lru_cache(maxsize=2)
def triangle(width):
    return np.triu_indices(width)


@dataclass(frozen=True)
class Counts:
    gram: np.ndarray
    rhs: np.ndarray

    @classmethod
    def build(cls, x, labels, classes):
        data = sparse.csr_matrix(x, dtype=np.int32)
        if (not data.has_canonical_format or np.any(data.data != 1)
                or data.shape[0] > MAX_ROWS or data.shape[0] != len(labels)
                or np.any(labels < 0) or np.any(labels >= classes)):
            raise ValueError("invalid binary design")
        indicator = np.eye(classes, dtype=np.int32)[labels]
        return cls((data.T @ data).toarray(), data.T @ indicator)

    def checked(self, ctx, rows):
        g, c = self.gram, self.rhs
        if (g.shape != (ctx.d, ctx.d) or c.shape != (ctx.d, ctx.k)
                or g.dtype != np.int32 or c.dtype != np.int32 or not 0 <= rows <= MAX_ROWS
                or g[-1, -1] != rows or g.min() < 0 or g.max() > rows
                or c.min() < 0 or c.max() > rows or not np.array_equal(g, g.T)
                or not np.array_equal(g.diagonal(), g[:, -1])
                or np.any(g > g.diagonal()[:, None]) or not np.array_equal(c.sum(axis=1), g.diagonal())
                or np.any(c > c[-1])):
            raise ValueError("inconsistent sufficient statistics")
        return self

    def encode(self):
        return zlib.compress(self.gram[triangle(len(self.gram))].astype(U16).tobytes()
                             +self.rhs.astype(U16).tobytes(), level=3)

    def combine(self, other, sign):
        if sign not in (1, -1):
            raise ValueError("invalid sign")
        return Counts(self.gram+sign*other.gram, self.rhs+sign*other.rhs)

    def equal(self, other):
        return np.array_equal(self.gram, other.gram) and np.array_equal(self.rhs, other.rhs)


@dataclass(frozen=True)
class Context:
    version: bytes
    mode: bytes
    d: int
    k: int
    base: int

    def __post_init__(self):
        if (type(self.version) is not bytes or len(self.version) != 32 or self.mode not in (ROW, MOMENT)
                or not 1 <= self.d <= 769 or not 1 <= self.k <= 150
                or not 1 <= self.base <= MAX_ROWS-SLOTS*SIZE):
            raise ValueError("unsupported context")

    def counts(self, compressed, rows):
        n = self.d*(self.d+1)//2
        raw = unzip(compressed, 2*(n+self.d*self.k))
        upper = np.frombuffer(raw, U16, count=n)
        i, j = triangle(self.d)
        g = np.empty((self.d, self.d), dtype=np.int32)
        g[i, j] = g[j, i] = upper
        c = np.frombuffer(raw, U16, offset=2*n).reshape(self.d, self.k).astype(np.int32)
        return Counts(g, c).checked(self, rows)

    def header(self, kind, slot, expected):
        if not 0 <= slot < SLOTS or not 0 <= expected <= 2*SLOTS:
            raise ValueError("invalid slot or revision")
        return HEADER.pack(kind, digest(self.mode+self.version), self.d, self.k, self.base, SIZE, slot, expected)

    def submit(self, slot, expected, x, labels):
        if (x.shape != (SIZE, self.d) or labels.shape != (SIZE,)
                or not np.issubdtype(labels.dtype, np.integer)
                or np.any(labels < 0) or np.any(labels >= self.k)
                or not np.isin(x, [0, 1]).all() or not x[:, -1].all()):
            raise ValueError("invalid source features")
        if self.mode == ROW:
            bits = np.packbits(x, axis=1, bitorder="little")
            payload = zlib.compress(labels.astype(U16).tobytes()+bits.tobytes(), level=3)
        else:
            payload = Counts.build(x, labels, self.k).checked(self, SIZE).encode()
        body = self.header(self.mode, slot, expected)+payload
        return body+digest(body)

    def revoke(self, slot, expected):
        body = self.header(DROP, slot, expected)
        return body+digest(body)

    def decode(self, packet):
        if (type(packet) is not bytes or not HEADER.size+32 <= len(packet) <= 2**21
                or packet[-32:] != digest(packet[:-32])):
            raise ValueError("invalid frame")
        kind, _, _, _, _, _, slot, expected = HEADER.unpack_from(packet)
        if kind not in (self.mode, DROP) or packet[:HEADER.size] != self.header(kind, slot, expected):
            raise ValueError("mismatched state context")
        payload = packet[HEADER.size:-32]
        if kind == DROP:
            if payload:
                raise ValueError("unexpected withdrawal body")
            return slot, expected, None
        if kind == MOMENT:
            return slot, expected, self.counts(payload, SIZE)
        span = (self.d+7)//8
        raw = unzip(payload, SIZE*(2+span))
        labels = np.frombuffer(raw, dtype=U16, count=SIZE)
        packed = np.frombuffer(raw, dtype=np.uint8, offset=2*SIZE).reshape(SIZE, span)
        bits = np.unpackbits(packed, axis=1, bitorder="little")
        if bits[:, self.d:].any():
            raise ValueError("noncanonical padding")
        return slot, expected, Counts.build(bits[:, :self.d], labels, self.k).checked(self, SIZE)
