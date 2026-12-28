"""Local framing and replay checks. The authorized sender and initial ledger are trusted."""
from dataclasses import dataclass
from hashlib import sha256
from struct import Struct

import numpy as np

from ... import bound as b

HEADER = Struct("<4s32sIIHHH")
DENSE = b"DR01"
SPARSE = b"SR01"
LABEL = Struct("<H")
U16 = np.dtype("<u2")
F64 = np.dtype("<f8")


def columns(x, row):
    values = slice(x.indptr[row], x.indptr[row+1])
    return x.indices[values].astype(U16, copy=False), x.data[values].astype(F64, copy=False)


def receipt(label, ids, values):
    """The array position binds the training-row number. Equal rows may have equal receipts."""
    return sha256(LABEL.pack(label)+ids.tobytes()+values.tobytes()).digest()


def encode(x, labels, row, number, version, sparse):
    if not 0 <= row < x.shape[0] or len(version) != 32:
        raise ValueError("invalid row or feature version")
    width = x.shape[1]
    if sparse:
        ids, values = columns(x, row)
        count, marker = len(ids), SPARSE
        body = ids.tobytes()+values.tobytes()
    else:
        count, marker = width, DENSE
        ids, values = columns(x, row)
        dense = np.zeros(width, dtype=F64)
        dense[ids] = values
        body = dense.tobytes()
    return HEADER.pack(marker, version, number, row, width, int(labels[row]), count)+body


@dataclass(frozen=True)
class Source:
    row: int
    label: int
    ids: np.ndarray | None
    values: np.ndarray

    def dense32(self, width, classes):
        if self.ids is None:
            u = self.values.astype(np.float32).reshape(1, width)
        else:
            u = np.zeros((1, width), dtype=np.float32)
            u[0, self.ids] = self.values
        v = np.zeros((1, classes), dtype=np.float32)
        v[0, self.label] = 1.
        return u, v


class Ledger:
    def __init__(self, x, labels, classes, version):
        if (not isinstance(version, bytes) or len(version) != 32 or x.format != "csr"
                or not x.has_canonical_format or x.dtype != np.float64
                or x.shape[1] > b.MAX_WIDTH or not 0 < x.shape[0] <= b.MAX_ROWS
                or len(labels) != x.shape[0] or not np.issubdtype(labels.dtype, np.integer)
                or not 0 < classes <= 65535 or np.any(labels < 0) or np.any(labels >= classes)
                or np.any(np.diff(x.indptr) <= 0) or not np.isfinite(x.data).all()
                or np.any(x.data <= 0.)):
            raise ValueError("invalid registration")
        self.version = version
        self.width, self.classes = x.shape[1], classes
        self.next = 1
        self.seen = np.zeros(x.shape[0], dtype=bool)
        self.tags = np.frombuffer(b"".join(receipt(int(label), *columns(x, row))
                                            for row, label in enumerate(labels)), dtype="V32")

    def parse(self, packet):
        if type(packet) is not bytes or len(packet) < HEADER.size:
            raise ValueError("malformed frame")
        tag, version, event, row, width, label, count = HEADER.unpack_from(packet)
        if (tag not in (DENSE, SPARSE) or version != self.version or width != self.width
                or event != self.next or event > b.MAX_DELETIONS
                or row >= len(self.tags) or self.seen[row] or label >= self.classes
                or not 0 < count <= width):
            raise ValueError("invalid version, shape, row, label or counter")
        if tag == SPARSE:
            if len(packet) != HEADER.size+10*count:
                raise ValueError("wrong sparse size")
            ids = np.frombuffer(packet, dtype=U16, count=count, offset=HEADER.size)
            values = np.frombuffer(packet, dtype=F64, count=count, offset=HEADER.size+2*count)
            if (ids[-1] >= width or np.any(ids[1:] <= ids[:-1])
                    or not np.isfinite(values).all() or np.any(values <= 0.)):
                raise ValueError("invalid sparse payload")
            expected = receipt(label, ids, values)
            edit = Source(row, label, ids, values)
        else:
            if count != width or len(packet) != HEADER.size+8*width:
                raise ValueError("wrong dense size")
            values = np.frombuffer(packet, dtype=F64, count=width, offset=HEADER.size)
            if not np.isfinite(values).all() or np.any(np.signbit(values)):
                raise ValueError("invalid dense payload")
            ids = np.flatnonzero(values).astype(U16)
            expected = receipt(label, ids, values[ids])
            edit = Source(row, label, None, values)
        if expected != self.tags[row].tobytes():
            raise ValueError("wrong row content")
        return edit
