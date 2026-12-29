"""An immutable, parent-bound affine field on explicit disjoint conditions.

The fixed classifier that assigns one of the extra coordinates is an input
contract. A column changes only the addressed raw tensor coordinates.
"""
from dataclasses import dataclass
from hashlib import sha256
import json

import numpy as np


def digest_array(x):
    a = np.ascontiguousarray(x, dtype='<f4')
    return sha256(str(a.shape).encode() + a.tobytes()).hexdigest()


@dataclass(frozen=True)
class Patch:
    owner: str
    slot: int
    words: bytes | None


class Field:
    def __init__(self, parent, identity, slots):
        a = np.asarray(parent)
        if (a.dtype != np.float32 or a.ndim != 2 or min(a.shape) < 1 or
                not np.isfinite(a).all() or type(slots) is not int or slots < 1 or
                not isinstance(identity, str) or not identity):
            raise ValueError("invalid field identity")
        self.owner = sha256(json.dumps([identity, digest_array(a), slots]).encode()).hexdigest()
        self.width, self.slots = len(a), slots

    def patch(self, slot, vector):
        if type(slot) is not int or not 0 <= slot < self.slots:
            raise ValueError("invalid slot")
        if vector is None:
            return Patch(self.owner, slot, None)
        value = np.asarray(vector)
        if (value.dtype.kind not in 'iuf' or value.shape != (self.width,) or
                not np.isfinite(value).all() or np.max(abs(value.astype(float)))>16):
            raise ValueError("invalid update")
        return Patch(self.owner, slot, value.astype('<f4').tobytes())

    def materialize(self, ledger):
        # Latest write per slot wins. Reconstruct from source bytes instead
        # of adding rounding errors or undoing updates by subtraction.
        columns = np.zeros((self.width, self.slots), dtype='<f4')
        for op in ledger:
            if (not isinstance(op, Patch) or op.owner != self.owner
                    or type(op.slot) is not int or not 0 <= op.slot < self.slots):
                raise ValueError("wrong lineage or slot")
            if op.words is None:
                columns[:,op.slot] = 0.
            else:
                if type(op.words) is not bytes or len(op.words)!=4*self.width:
                    raise ValueError("damaged field")
                a = np.frombuffer(op.words, dtype='<f4')
                if not np.isfinite(a).all() or np.max(abs(a))>16:
                    raise ValueError("damaged field")
                columns[:,op.slot] = a
        return columns

    def apply(self, raw, slot, ledger):
        x, s = np.asarray(raw), np.asarray(slot)
        if (x.dtype != np.float32 or x.ndim<1 or x.shape[-1]!=self.width
                or not np.isfinite(x).all() or s.shape!=x.shape[:-1]
                or s.dtype.kind!='i' or np.any(s < -1) or np.any(s>=self.slots)):
            raise ValueError("invalid raw scores or routing")
        columns = self.materialize(ledger)
        out = x.copy()
        for i,row in enumerate(columns.T):
            mask = s==i
            active = row!=0
            if np.any(mask) and np.any(active):
                # Leave unrelated output cells bitwise intact, including -0.
                part = x[mask].copy()
                part[:,active] += row[active]
                out[mask] = part
        if not np.isfinite(out).all():
            raise ValueError("numeric range")
        return out
