"""Integer decisions with a conservative abstain-and-recompute rule."""
import ctypes as ct
from struct import pack
import numpy as np

from batch_read import Batch
from massive_cell import respond
from massive_panel import require
from native_entry import WordMachine

SCALE = 1 << 24
IMAGE = "7909fd939c126b57e1fb266b1dfe4ab404ec64b9b133d8444698a300e7d08ed6"


def bound(d, ranked=False):
    return d*(4*SCALE+1)+(1<<19)+((1<<23) if ranked else 0)


def select(scores, owner):
    return scores.argmax(axis=1) if owner is None else respond(scores, owner)


def classify(scores, width, ranked):
    best = scores.argmax(axis=1)
    if scores.shape[1] == 1:
        return best, np.ones(len(best), dtype=bool)
    top = np.partition(scores, -2, axis=1)[:, -2:]
    return best, top[:, 1]-top[:, 0] > 2*bound(width, ranked)


class FixedRead(WordMachine):
    image = IMAGE

    def invoke(self, data, output, scratch, expected=None):
        if not (0 <= output <= 8*(1+64*150) and 0 <= scratch <= 32+8*384*(150+64)):
            raise ValueError("capacity")
        first = ct.create_string_buffer(data + b"\x8d"*16)
        second = ct.create_string_buffer(b"\x6e"*(output + 16))
        third = ct.create_string_buffer(b"\xbe"*(scratch + 16))
        code = self.run(first, len(data), second, output, third, scratch)
        length = 0 if code else output if expected is None else expected
        if (code not in (0,1,2,3) or first.raw != data + b"\x8d"*16 + b"\0" or
                second.raw[length:] != b"\x6e"*(output+16-length) + b"\0" or
                third.raw[scratch:] != b"\xbe"*16 + b"\0"):
            raise ArithmeticError("buffer or return code")
        return (code, None) if code else (0, second.raw[:length])

    def integer(self, w, x, version):
        n, d = x.shape
        c, width = w.shape
        require(d == width and 0 < d <= 384 and 0 < c <= 150 and 0 < n <= 64, "shape")
        data = pack("<4Q", d, c, n, version) + w.astype("<f8", copy=False).tobytes()
        data += x.astype("<f8", copy=False).tobytes()
        code, raw = self.invoke(data, 8*(1+n*c), len(data))
        require(code == 0 and raw[:8] == pack("<Q", version), "snapshot")
        return np.frombuffer(raw, dtype="<i8", offset=8).reshape(n, c)


class Decide:
    def __init__(self, q_image, full_image):
        self.quantized = FixedRead(q_image)
        self.full = Batch(full_image)

    def exact(self, w, x, version):
        raw = self.full.predict(w, x, version)
        return np.frombuffer(raw, dtype="<f8").reshape(len(x), len(w))

    def __call__(self, w, x, version, owner=None):
        if owner is not None:
            require(owner.shape == (len(w),) and owner.dtype.kind in "iu", "owner")
        # Caller holds the snapshot for the entire operation, including fallback.
        q = self.quantized.integer(w, x, version)
        best, sure = classify(q, x.shape[1], owner is not None)
        if not sure.all():
            best[~sure] = select(self.exact(w, x[~sure], version), owner)
        return best, sure, q
