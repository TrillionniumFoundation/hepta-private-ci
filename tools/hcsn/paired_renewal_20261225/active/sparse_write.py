"""Write parent-closed conditional likelihood increments to a compact causal prefix classifier."""

from dataclasses import dataclass
import hashlib
import struct

import numpy as np
from paired import CURVE

BYTE_CAP = 25568 * 4
COEFF_BYTES = np.array(CURVE["pieces"], dtype="<f4").nbytes
HEADER = 256
BASE = 128 * 4 + HEADER + 4
SCALE = 16
MAGIC = b"HCSN-W01"


@dataclass
class Table:
    bias: np.ndarray
    codes: np.ndarray
    ptr: np.ndarray
    labels: np.ndarray
    values: np.ndarray
    frequencies: np.ndarray | None = None
    gains: np.ndarray | None = None

    def footprint(self):
        return BASE + 8 * len(self.codes) + 2 * len(self.labels)

    def stats(self):
        return dict(
            rows=len(self.codes),
            weights=len(self.labels),
            counts=np.bincount(self.codes >> 28, minlength=5)[1:].tolist(),
            packed=self.footprint(),
            max=float(self.values.max()),
            biases=len(self.bias),
        )

    def pack(self):
        q = np.rint(self.values * SCALE)
        if np.max(q) > 255 or np.min(q) < 0:
            raise ValueError("quantizer")
        body = b"".join(
            a.astype(dtype, copy=False).tobytes()
            for a, dtype in zip(
                (self.bias, self.codes, self.ptr, self.labels, q),
                ("<f4", "<u4", "<u4", "u1", "u1"),
                strict=True,
            )
        )
        head = struct.pack(
            "<8sIII32s",
            MAGIC,
            len(self.codes),
            len(self.labels),
            SCALE,
            hashlib.sha256(body).digest(),
        )
        blob = head.ljust(HEADER, b"\0") + body
        if len(blob) != self.footprint():
            raise ValueError("size")
        return blob

    @staticmethod
    def unpack(blob):
        magic, n, m, scale, digest = struct.unpack_from("<8sIII32s", blob)
        if (
            magic != MAGIC
            or scale != SCALE
            or len(blob) != BASE + 8 * n + 2 * m
            or digest != hashlib.sha256(blob[HEADER:]).digest()
            or any(blob[52:HEADER])
        ):
            raise ValueError("model")
        cursor = HEADER

        def take(count, dtype):
            nonlocal cursor
            v = np.frombuffer(blob, dtype, count, cursor)
            cursor += v.nbytes
            return v

        bias = take(128, "<f4").astype(np.float64)
        code = take(n, "<u4")
        ptr = take(n + 1, "<u4")
        label = take(m, "u1")
        values = take(m, "u1") / scale
        if (
            n == 0
            or m == 0
            or ptr[0] != 0
            or ptr[-1] != m
            or not np.all(ptr[1:] > ptr[:-1])
            or label.max() >= 128
            or not np.all(np.isfinite(bias))
            or np.any(code[:-1] >= code[1:])
        ):
            raise ValueError("sparse layout")
        if np.any((code >> 28) < 1) or np.any((code >> 28) > 4):
            raise ValueError("order")
        child = (code >> 28) > 1
        p = parents(code[child])
        if not np.isin(p, code).all():
            raise ValueError("missing ancestor")
        return Table(bias, code, ptr, label, values)

    def select(self, ids):
        ids = np.sort(np.array(ids, dtype=np.int64))
        starts = self.ptr[ids]
        lengths = self.ptr[ids + 1] - starts
        ptr = np.r_[0, np.cumsum(lengths)]
        idx = np.repeat(starts - ptr[:-1], lengths.astype(np.int64)) + np.arange(
            ptr[-1]
        )
        return Table(
            self.bias, self.codes[ids], ptr, self.labels[idx], self.values[idx]
        )

    def truncate(self, order):
        return self.select(np.flatnonzero(self.codes >> 28 <= order))

    def under(self, cap, ranking):
        if ranking not in ["frequency", "yield"]:
            raise ValueError("order policy")
        size = 8 + 2 * np.diff(self.ptr)
        order = self.codes >> 28
        use = order <= 2
        cost = int(size[use].sum()) + BASE
        if cost > cap:
            raise ValueError("order 2 does not fit")
        metric = self.frequencies if ranking == "frequency" else self.gains / size
        for level in (3, 4):
            ids = np.flatnonzero(order == level)
            ids = ids[np.isin(parents(self.codes[ids]), self.codes[use])]
            for i in ids[np.lexsort((self.codes[ids], -metric[ids]))]:
                if cost + size[i] <= cap:
                    use[i] = True
                    cost += int(size[i])
        selected = self.select(np.flatnonzero(use))
        if cost != selected.footprint() or cost > cap:
            raise ValueError("budget")
        return selected


def parents(c):
    k = (c >> 28) - np.uint32(1)
    return (k << 28) | (c & ((np.uint32(1) << (7 * k)) - 1))


def compile_table(model):
    base, rows = model
    previous = base[None]
    oldkeys = np.array([0], dtype=np.uint32)
    codes = []
    ptr = []
    labels = []
    values = []
    freq = []
    gain = []
    for n, (keys, counts) in enumerate(rows, 1):
        # Most recent byte is in the highest occupied 7-bit field. The parent
        # drops the OLDEST byte, i.e. shifts down once, not a low-bit mask.
        ids = np.searchsorted(oldkeys, keys >> 7)
        if not np.array_equal(oldkeys[ids], keys >> 7):
            raise ArithmeticError("parent")
        q = previous[ids]
        total = counts.sum(1)
        i, j = np.nonzero(counts)
        corr = np.log1p(counts[i, j] / (8 * q[i, j]))
        ll = np.bincount(
            i, corr * counts[i, j], minlength=len(keys)
        ) - total * np.log1p(total / 8)
        if ll.min() < -1.0e-8:
            raise ArithmeticError("negative gain")
        # Canonical layout stores each key newest byte first (little-endian).
        canonical = sum(
            (((keys >> (7 * h)) & 127) << (7 * (n - 1 - h))) for h in range(n)
        )
        codes.append((np.uint32(n) << 28) | canonical)
        ptr.append(np.bincount(i, minlength=len(keys)))
        labels.append(j.astype("u1"))
        values.append(corr)
        freq.append(total)
        gain.append(ll)
        previous = (counts + 8 * q) / (total[:, None] + 8)
        oldkeys = keys
    code = np.concatenate(codes)
    size = np.concatenate(ptr)
    sort = np.argsort(code)
    oldptr = np.r_[0, np.cumsum(size)]
    newptr = np.r_[0, np.cumsum(size[sort])]
    idx = np.repeat(oldptr[sort] - newptr[:-1], size[sort]) + np.arange(newptr[-1])
    t = Table(
        np.log(base),
        code[sort],
        newptr,
        np.concatenate(labels)[idx],
        np.concatenate(values)[idx],
        np.concatenate(freq)[sort],
        np.concatenate(gain)[sort],
    )
    if np.any(t.codes[:-1] >= t.codes[1:]):
        raise ArithmeticError("keys")
    return t


def lookup(table, x):
    n = len(x)
    if n % 64 or x.min() < 0 or x.max() >= 128:
        raise ValueError("causal windows")
    # Window-cold previous bytes occupy more significant fields.
    pos = np.arange(n) % 64
    code = np.zeros(n, dtype=np.uint32)
    for k in range(4):
        code |= np.roll(x, k).astype(np.uint32) << (7 * k)
        word = code | (np.uint32(k + 1) << 28)
        idx = np.minimum(len(table.codes) - 1, np.searchsorted(table.codes, word))
        hits = np.flatnonzero((pos >= k) & (table.codes[idx] == word))
        yield hits, idx[hits]


def predict(table, x, strength=1.0):
    scores = np.broadcast_to(table.bias, (len(x), 128)).copy()
    for hits, rows in lookup(table, x):
        if len(rows) == 0:
            continue
        a = table.ptr[rows].astype(np.int64)
        lens = table.ptr[rows + 1] - a
        p = np.r_[0, np.cumsum(lens)]
        elems = np.repeat(a - p[:-1], lens) + np.arange(p[-1])
        scores[np.repeat(hits, lens), table.labels[elems]] += (
            strength * table.values[elems]
        )
    scores -= scores.max(1, keepdims=True)
    scores -= np.log(np.exp(scores).sum(1, keepdims=True))
    return scores
