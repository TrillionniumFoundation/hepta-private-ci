"""Exact total-variation comparisons on paired desk scores."""
from collections import Counter
import ctypes as ct
from hashlib import sha256
from pathlib import Path
from struct import Struct

from interval_runtime import Kernel,check

PIN = "a2cd5e8de9d847be729d0930f3e368b912e609cbf72fed0dba5823c7a5001ede"
HEAD = Struct("<HHHH")
PAIR = Struct("<BBH")
OUT = Struct("<QQQQQ")
MAGIC = 12614
SCORES = (-5,-4,-3,-2,-1,0,96,97)


def gain(a,b):
    return SCORES[b]-SCORES[a]


def encode(counts,k):
    rows = sorted(counts.items(),key=lambda r:(-gain(*r[0]),r[0]))
    n = sum(counts.values())
    check(all(type(c) is int and 1<=c<=65535 for pair,c in rows)
          and 0<=k<=n<=65535 and n>0,"mass")
    return HEAD.pack(MAGIC,n,k,len(rows))+b"".join(PAIR.pack(a,b,w) for (a,b),w in rows)


def transfer(hist,k):
    # Fill the smallest value by moving unit mass downwards, stopping if there is no slack.
    low = min(hist)
    result = sum(z*n for z,n in hist.items())
    for value,n in sorted(hist.items(),reverse=True):
        if value==low or not k:
            break
        change = min(k,n)
        result-=change*(value-low)
        k-=change
    return result


def assess(rows,n,k):
    histogram = Counter()
    for a,b,c in rows:
        histogram[gain(a,b)]+=c
    mean = transfer(histogram,0)
    worst = transfer(histogram,k)
    slack = 2*n
    floors = []
    for x in range(7):
        deltas = Counter()
        for a,b,c in rows:
            deltas[(a<=x)-(b<=x)]+=c
        if deltas[-1]:
            slack = min(slack,deltas[1]-deltas[-1])
        floors.append(transfer(deltas,k))
    weak = min(floors)>=0
    check(weak==(slack>=2*k),"sharp threshold")
    return int(weak and worst>0),int(weak),n+slack,mean+102*n,worst+102*n


def reference(payload,out,work):
    if len(payload)<HEAD.size:
        return 1,b""
    tag,n,k,m = HEAD.unpack_from(payload)
    if tag!=MAGIC or n==0 or k>n or not 1<=m<=64 or len(payload)!=8+4*m:
        return 1,b""
    if out<OUT.size:
        return 4,b""
    rows = list(PAIR.iter_unpack(payload[8:]))
    if any(max(a,b)>7 or not c for a,b,c in rows) or sum(w for a,b,w in rows)!=n:
        return 2,b""
    keys = [gain(a,b) for a,b,c in rows]
    if keys!=sorted(keys,reverse=True):
        return 2,b""
    return 0,OUT.pack(*assess(rows,n,k))


class Native(Kernel):
    def __init__(self,folder):
        lib = Path(folder)/"desk_fosd.so"
        check(lib.is_file() and not lib.is_symlink() and sha256(lib.read_bytes()).hexdigest()==PIN,"library")
        self.library = ct.CDLL(str(lib.resolve()))
        self.fn = self.library.f0
        self.fn.argtypes = [ct.c_void_p,ct.c_uint64]*3
        self.fn.restype = ct.c_uint64
        self.reference = reference

    def judge(self,data):
        status,answer = self.checked(data,OUT.size,0)
        check(status==0,"acceptance input")
        return OUT.unpack(answer)


def limit(engine,counts):
    n = sum(counts.values())
    lo,hi = -1,n+1
    while hi-lo>1:
        mid = (lo+hi)//2
        if engine.judge(encode(counts,mid))[0]:
            lo = mid
        else:
            hi = mid
    return lo
