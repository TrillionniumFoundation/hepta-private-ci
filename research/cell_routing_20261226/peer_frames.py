"""Public replay protocol. Local manifests and transport are trusted in this experiment."""
from dataclasses import dataclass
from hashlib import sha256
import sqlite3
from struct import Struct
import zlib

import numpy as np

from compact import D, solve, q24
from prefix import require

HEAD = Struct("<4s32sBBBB")
UP = np.triu_indices(D)
ACTIVE = {1: 3, 2: 2}
LIMIT = 65535


def digest(buf):
    return sha256(buf).hexdigest()


@dataclass(frozen=True)
class Manifest:
    token: bytes
    actions: int
    sizes: tuple

    @property
    def full(self):
        return (1 << len(self.sizes))-1

    def rows(self, epoch, mask):
        require(type(epoch) is int and epoch in ACTIVE and type(mask) is int and
                0 < mask <= self.full, "epoch or participants")
        return tuple(sum(r[t] for i, r in enumerate(self.sizes) if mask >> i & 1)
                     for t in range(ACTIVE[epoch]))

    def validate(self, epoch, mask, m):
        sizes = self.rows(epoch,mask)
        require(m.shape == (len(sizes),D+self.actions,D) and m.dtype == np.dtype("<i8"),
                "matrix profile")
        g, b = m[:,:D], m[:,D:]
        n = np.array(sizes,dtype=np.int64)
        require((m >= 0).all() and (m <= n[:,None,None]).all(), "range")
        require(np.array_equal(g[:,-1,-1],n), "mass")
        require(np.array_equal(g,np.swapaxes(g,1,2)), "symmetry")
        diag = g[:,-1,:]
        require(np.array_equal(g.diagonal(axis1=1,axis2=2),diag), "binary diagonal")
        require(np.array_equal(b.sum(axis=1),diag), "one hot")
        require((g <= diag[:,None,:]).all() and (g >= diag[:,None,:]+diag[:,:,None]
                                                 - n[:,None,None]).all(), "joint bounds")
        require((b <= b[:,:,[-1]]).all(), "target bounds")

    def encode(self, epoch, mask, m):
        self.validate(epoch,mask,m)
        header = HEAD.pack(b"PR04",self.token,self.actions,epoch,mask,ACTIVE[epoch])
        raw = np.column_stack((m[:,UP[0],UP[1]],m[:,D:].reshape(len(m),-1))).astype("<u2")
        return header + zlib.compress(raw.tobytes(),level=3)

    def decode(self, buf, epoch, mask):
        self.rows(epoch,mask)
        require(type(buf) is bytes and HEAD.size < len(buf) <= 24000, "frame")
        require(HEAD.unpack_from(buf) ==
                (b"PR04",self.token,self.actions,epoch,mask,ACTIVE[epoch]), "identity")
        size = 2 * ACTIVE[epoch] * (len(UP[0])+D*self.actions)
        dec = zlib.decompressobj()
        try:
            plain = dec.decompress(buf[HEAD.size:],size+1)
        except zlib.error as e:
            raise ValueError("compressed data") from e
        require(dec.eof and not dec.unused_data and not dec.unconsumed_tail
                and len(plain)==size, "length")
        flat = np.frombuffer(plain,dtype="<u2").reshape(ACTIVE[epoch],-1)
        m = np.empty((len(flat),D+self.actions,D),dtype="<i8")
        m[:,UP[0],UP[1]] = flat[:,:len(UP[0])]
        m[:,UP[1],UP[0]] = flat[:,:len(UP[0])]
        m[:,D:] = flat[:,len(UP[0]):].reshape(len(flat),-1,D)
        self.validate(epoch,mask,m)
        return m


def bind(data, nodes, profile):
    require(nodes in (1,2,4,8) and 1 <= data.actions <= 16 and
            1 <= len(data.x) <= LIMIT, "public simulation limits")
    require(set(data.teacher) == {0,1,2} and (data.group >= 0).all() and
            (data.group < 10000).all() and (data.trial >= 0).all() and
            (data.trial < 4).all() and (data.step >= 0).all() and
            (data.step < 65536).all(), "key range")
    keys = np.sort(data.sample_keys().astype("<i8"))
    require(len(np.unique(keys)) == len(keys), "duplicate sample")
    sizes = tuple(tuple(int(np.count_nonzero((data.teacher == s) & (data.group % nodes == i)))
                        for s in range(3)) for i in range(nodes))
    token = sha256(b"public-4" + bytes.fromhex(profile) + bytes([nodes])
                   + keys.tobytes()).digest()
    return Manifest(token,data.actions,sizes)


def model(m):
    w = solve(m.sum(axis=0))
    return {"moments":digest(m.tobytes()), "weights":digest(w.tobytes()),
            "q24":digest(q24(w).tobytes())}


class Replica:
    def __init__(self,spec,rank,local):
        self.spec, self.mask, self.m = spec, 1 << rank, local.copy()
        spec.validate(1,self.mask,self.m)
        self.history = {}

    def receive(self,expected,frame):
        added = self.spec.decode(frame,1,expected)
        key = digest(added.tobytes())
        if expected in self.history:
            require(self.history[expected]==key,"conflict")
            return False
        require(self.mask & expected == 0, "overlap")
        merged = self.m + added
        self.spec.validate(1,self.mask | expected,merged)
        self.mask |= expected
        self.m = merged
        self.history[expected] = key
        return True

    def finish(self):
        require(self.mask == self.spec.full, "partial")
        return self.spec.encode(1,self.mask,self.m)


class Ledger:
    """One installed version. Withdrawal is terminal in this two-epoch demo."""
    def __init__(self,path,spec):
        self.spec = spec
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("CREATE TABLE IF NOT EXISTS records "
                        "(id INTEGER PRIMARY KEY CHECK(id=1), epoch INTEGER, frame BLOB)")

    def read(self):
        row = self.db.execute("SELECT epoch, frame FROM records WHERE id=1").fetchone()
        if row is None:
            return None
        e,body = row
        return e,self.spec.decode(body,e,self.spec.full)

    def commit(self,epoch,frame,after_write=None):
        m = self.spec.decode(frame,epoch,self.spec.full)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            old = self.read()
            if old is None:
                require(epoch==1,"missing predecessor")
            else:
                e, prev = old
                require(epoch >= e,"withdrawn")
                if epoch == e:
                    require(np.array_equal(prev,m),"conflicting replay")
                    return False
                require(e == 1 and epoch == 2 and np.array_equal(prev[:2],m),
                        "withdrawal changed survivor")
            self.db.execute("INSERT OR REPLACE INTO records VALUES(1,?,?)",(epoch,frame))
            if after_write is not None:
                after_write()
        return True

    def withdraw(self,after_write=None):
        old = self.read()
        require(old is not None and old[0]==1,"unexpected predecessor")
        return self.commit(2,self.spec.encode(2,self.spec.full,old[1][:2]),after_write)

    def close(self):
        self.db.close()
