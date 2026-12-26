"""Local block updates of a finalized binary ranking head and its derived index."""
from dataclasses import dataclass
from hashlib import sha256
from itertools import combinations
from struct import pack

import numpy as np

from compact import Q, q24
from head_profile import B
from optimizers import adam_steps
from prefix import require
from table_gate import BITS

ALL = np.arange(16)
TRIALS = {k:np.asarray(list(combinations(range(16), k))) for k in (1,2,4)}


def expand(index):
    return (4*index[..., None]+np.arange(4)).reshape(*index.shape[:-1], -1)


def edit(h, b, old, mode):
    require(old.shape == (64,) and old.dtype == np.dtype("<i8"), "parent coordinates")
    if mode == "full":
        return ALL, q24(np.linalg.solve(h, b))
    w = old/Q
    residual = b-h@w
    if mode == "diagonal":
        score = (residual**2/np.diag(h)).reshape(16,4).sum(axis=1)
        groups = np.sort(np.argsort(-score,kind="stable")[:2])
        idx = expand(groups)
        step = np.linalg.solve(h[np.ix_(idx,idx)], residual[idx])
        return groups, q24(w[idx]+step)
    groups = TRIALS[mode]
    idx = expand(groups)
    block = h[idx[:, :, None],idx[:, None, :]]
    rhs = residual[idx]
    step = np.linalg.solve(block,rhs[:, :, None])[:, :, 0]
    gain = np.einsum("ij,ij->i",rhs,step)
    k = int(gain.argmax())
    return groups[k], q24(w[idx[k]]+step[k])


def adam(h, b, old):
    for t, (x,) in adam_steps([old/Q], lambda p: [h@p[0]-b]):
        if t:
            yield t, q24(x)


def improvement(h, b, old, new):
    """Numerator of twice the objective change times Q squared, with Python integers."""
    a = old.astype(object)
    d = new.astype(object)-a
    r = b.astype(object)*Q-h.astype(object)@a
    return int(d@(2*r-h.astype(object)@d))


def table(values):
    return (4*B+values.reshape(-1,4)@BITS.T).astype("<u4")


def identity(epoch, profile, values):
    require(type(epoch) is int and 0 < epoch < (1 << 64) and
            type(profile) is bytes and len(profile) == 32, "schema")
    require(values.dtype == np.dtype("<i8") and values.shape == (64,) and
            values.min() >= -B and values.max() <= B, "parameters")
    return sha256(b"research.binary-pointer.generation.v1\0"+profile+
                  pack(">Q", epoch)+values.tobytes()).digest()


def encode(groups, values):
    require(len(groups) in (1,2,4,16) and np.array_equal(groups,np.unique(groups)) and
            groups[0] >= 0 and groups[-1] < 16 and groups.dtype.kind in "iu", "mask")
    require(values.dtype == np.dtype("<i8") and values.shape == (4*len(groups),) and
            values.min() >= -B and values.max() <= B, "patch")
    mask = sum(1 << int(k) for k in groups)
    return pack("<H",mask)+values.astype("<i4").tobytes()


@dataclass(frozen=True)
class Patch:
    parent: bytes
    payload: bytes
    result: bytes


class Local:
    """Single-writer arithmetic model. Expects trusted original parameters and scope."""
    def __init__(self, epoch, profile, w):
        self.epoch = epoch
        self.profile = profile
        self.key = identity(epoch, profile, w)
        self.w = w.copy()
        self.cache = table(w)

    def propose(self, groups, values):
        payload = encode(groups, values)
        child = self.w.copy()
        child[expand(groups)] = values
        return Patch(self.key, payload, identity(self.epoch+1,self.profile,child))

    def apply(self, patch):
        require(self.key == patch.parent and type(patch.payload) is bytes and
                len(patch.payload) >= 2, "current parent")
        mask = int.from_bytes(patch.payload[:2],"little")
        indices = np.flatnonzero((mask >> ALL) & 1)
        require(len(indices) in (1,2,4,16) and len(patch.payload) == 2+16*len(indices), "length")
        values = np.frombuffer(patch.payload, dtype="<i4", offset=2).astype("<i8")
        updated = self.w.copy()
        updated[expand(indices)] = values
        key = identity(self.epoch+1,self.profile,updated)
        require(key == patch.result, "post-edit identity")
        new_table = table(values)
        # Single in-process writer, no concurrent readers or claims about durable transactions.
        self.cache[indices] = new_table
        self.epoch += 1
        self.key = key
        self.w = updated
