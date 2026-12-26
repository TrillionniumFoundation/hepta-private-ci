"""Exact structural co-occurrences and a shared explicit exchange budget."""
from collections import Counter

import numpy as np

from ..direct_pcg.wire import VALIDATION,Channel,width
from ..direct_shards.wire import COUNT
from ..model import check
from ..transport.frames import HEADER


BLOCK = 34
S = 65
TRI = np.triu_indices(S)
K = len(TRI[0])
PATH = (4,1,16)


def size(n):
    check(1<=n<=512,"count")
    return (K*n.bit_length()+7)//8


def pack(matrix,n):
    check(matrix.shape==(S,S) and np.array_equal(matrix,matrix.T),"block")
    v = matrix[TRI].astype(np.int64)
    check(np.array_equal(v,matrix[TRI]) and 0<=min(v) and n==max(v)==v[0],"count range")
    flags = ((v[:,None] >> np.arange(n.bit_length())) & 1).astype("u1")
    raw = np.packbits(flags,bitorder="little").tobytes()
    check(len(raw)==size(n),"block width")
    return raw


def unpack(raw,n):
    check(len(raw)==size(n),"block width")
    flags = np.unpackbits(np.frombuffer(raw,"u1"),bitorder="little")
    b = n.bit_length()
    check(not flags[K*b:].any(),"padding")
    v = flags[:K*b].reshape(K,b)@(1<<np.arange(b))
    check(max(v)==v[0]==n,"count range")
    a = np.empty((S,S))
    a[TRI] = a[TRI[::-1]] = v
    check(np.array_equal(a[0],np.diag(a)),"intercept")
    return a


def allocation(rows,cap,kind,block,warm):
    h,p = HEADER.size,width(kind)
    extra = sum(h+size(len(y)) for _,y in rows[1:]) if block else 0
    first = 7*(h+COUNT.size+2*p)+extra
    again = 7*(h+COUNT.size+p) if warm else 0
    exchange = 14*(h+p)
    n = len(PATH)
    initial = first+(n-1)*again
    fresh = (cap-first-VALIDATION)//exchange
    strict = (cap-initial-n*VALIDATION)//(n*exchange)
    return dict(cap=cap,first=first,extra=extra,again=again,exchange=exchange,
                validation=VALIDATION,fresh=fresh,strict=strict,
                minimum=first+VALIDATION+int(warm)*exchange,
                path_minimum=initial+n*(VALIDATION+int(warm)*exchange))


class Link(Channel):
    """Each solve draws from a fixed reservation, including its own validation."""

    def __init__(self,plan,kind,cached,strict):
        self.cost = Counter()
        self.kind = kind
        self.initial = plan["again" if cached else "first"]
        self.round = plan["exchange"]
        self.rounds = plan["strict" if strict else "fresh"]
        check(self.rounds>=0,"allocation")
        self.cap = self.initial+self.rounds*self.round+VALIDATION
        check(self.cap<=plan["cap"],"reservation")
