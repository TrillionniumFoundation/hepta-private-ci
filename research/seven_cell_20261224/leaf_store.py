"""Packed accepted counters and exact inference for the Bayesian pruning arm only."""
import ctypes as ct
from hashlib import sha256
import json
import math
from pathlib import Path
import struct

from branch_model import CAP, DEPTH, Q, Tree, ensure

RADICES = (2,8,2,6,6,6,6,2)
LIMIT = math.prod(RADICES)
ROW = struct.Struct("<IQ")
HEADER = struct.Struct("<4sIII")
VERSION = b"KTL1"
EMPTY = HEADER.pack(VERSION,0,0,0)


def encode(path):
    ensure(type(path) is tuple and len(path)==DEPTH,"path dimension")
    z = 0
    for v,b in zip(path,RADICES,strict=True):
        ensure(type(v) is int and 0<=v<b,"invalid path")
        z = z*b+v
    return z


def decode(k):
    ensure(type(k) is int and 0<=k<LIMIT,"key range")
    path = []
    for b in reversed(RADICES):
        k,v = divmod(k,b)
        path.append(v)
    return tuple(reversed(path))


def restore(raw, expected, step):
    ensure(type(raw) is bytes and HEADER.size<=len(raw)<=HEADER.size+LIMIT*ROW.size,
           "record length")
    ensure(sha256(raw).digest()==expected,"snapshot identity")
    tag,generation,rows,total = HEADER.unpack_from(raw)
    ensure(tag==VERSION and generation==step and generation<=total and
           len(raw)==HEADER.size+rows*ROW.size and (generation==0)==(total==0),
           "snapshot type, generation or length")
    state = {}
    last = -1
    observed = 0
    for key,packed in ROW.iter_unpack(memoryview(raw)[HEADER.size:]):
        n,s = packed&CAP, packed>>32
        ensure(last<key<LIMIT and 0<=s<=n and n>0,"invalid leaf")
        state[key] = packed
        last = key
        observed += n
    ensure(observed==total,"row conservation")
    return state,total


def expand(state):
    t = Tree()
    for k,v in state.items():
        t.add(decode(k),v&CAP,v>>32)
    t.evidence()
    return t


def predict(t,path,kernel):
    # No observation below the first absent prefix. On the sole observed leaf
    # under a prefix, stopping or descending predicts the identical KT value.
    encode(path)
    leaf = t.data.get(path,(0,0))[0]
    top = next(i for i in range(DEPTH+1) if t.data.get(path[:i],(0,0))[0]==leaf)
    n,s = t.data.get(path[:top],(0,0))
    _,v = kernel.vote(n,s,0,Q,0)
    for i in range(top-1,-1,-1):
        key = path[:i]
        n,s = t.data[key]
        w = math.floor(Q*t.weights[key]+.5)
        _,v = kernel.vote(n,s,v,w,0)
    return v,top


def ref(old,key,requested,n,s):
    a,b = old&CAP,old>>32
    if not (0<=key==requested<LIMIT and 0<n<=CAP and 0<=s<=n and b<=a and a+n<=CAP):
        return 0
    return ((b+s)<<32)|(a+n)


class Store:
    def __init__(self,lib):
        pin = json.loads(Path(__file__).with_name("leaf_build.json").read_bytes())
        ensure(sha256(lib.read_bytes()).hexdigest()==pin["modules"]["leaf_update"]["shared_sha256"],
               "leaf library")
        self.fn = ct.CDLL(str(lib.resolve())).leaf_update
        self.fn.argtypes = [ct.c_uint64]*5
        self.fn.restype = ct.c_uint64
        self.calls = 0

    def apply(self,raw,expected,generation,feedback):
        state,total = restore(raw,expected,generation)
        seen = set()
        for path,n,s in feedback:
            key = encode(path)
            ensure(type(n) is int and type(s) is int and
                   0<=s<=n and n>0 and total+n<=CAP and key not in seen,
                   "feedback count, duplicate or overflow")
            seen.add(key)
            args = state.get(key,0),key,encode(path),n,s
            packed = self.fn(*args)
            self.calls += 1
            ensure(packed and packed==ref(*args),"leaf transition")
            state[key] = packed
            total += n
        ensure(bool(seen),"empty feedback")
        return HEADER.pack(VERSION,generation+1,len(state),total)+b"".join(
            ROW.pack(k,v) for k,v in sorted(state.items()))
