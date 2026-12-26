"""One field for the old spending bit and a transferable decision state."""
from bisect import bisect_left
from functools import lru_cache
from ..direct_flight.simulator import check


def width(count):
    check(count>=1,"states")
    return ((2*count-1).bit_length()+7)//8


def pack(index,level,count):
    check(0<=index<count and level in (0,1),"selector")
    return (2*index+level).to_bytes(width(count),"big")


def receive(raw,count):
    check(len(raw)==width(count),"field")
    index,level = divmod(int.from_bytes(raw,"big"),2)
    check(index<count,"unused")
    return index,level


def confirm(sent,returned):
    check(sent==returned,"missing or mismatched echo")


def step(m,z):
    check(m>=0 and z in (0,1,2),"state")
    return m if z==2 or not m else max(0,m+4 if z else m-11)


def margin(s,f):
    return max(0,1+4*s-11*f)


def counts(j):
    # Every path can take its successes before its failures.
    for s in range(j+1):
        for f in range(min(j-s,(11+4*s)//11)+1):
            yield s,f


def size(j):
    return sum(min(j-s,(11+4*s)//11)+1 for s in range(j+1))


@lru_cache(None)
def reached(j):
    if not j:
        return (1,)
    before = reached(j-1)
    return tuple(sorted({step(m,z) for m in before for z in (0,1,2)}))


@lru_cache(None)
def cuts(r):
    if not r:
        return ()
    new = (11*f-4*(r-1-f) for f in range(r))
    return tuple(sorted(set(cuts(r-1)) | {d for d in new if d>=0}))


def compact(values):
    labels = {}
    return {m:labels.setdefault(code,len(labels)) for m,code in values}


def partition(j,r):
    return compact((m,bisect_left(cuts(r),m)) for m in reached(j))


def quotient(j,r,following):
    def signature(m):
        return (bool(m),*(following[step(m,z)] for z in range(3)))
    groups = compact((m,signature(m)) for m in reached(j))
    check(groups==partition(j,r),"threshold vs backward refinement")
    return groups


@lru_cache(None)
def scan(h):
    # Ordered counts per elapsed deployment at the instant of handoff.
    for i in range(h+1):
        reached(i)
        cuts(i)
    return dict(finite=[len(set(partition(j,h-j).values())) for j in range(h)],
                unlimited=[len(reached(j)) for j in range(h)],
                full=[size(j) for j in range(h)],
                latch=[1]+[2]*(h-1))


def boundary(key,limit=512):
    lo,hi = 1,limit
    if max(scan(hi)[key])<=128:
        return None
    while lo+1<hi:
        mid = (lo+hi)//2
        if max(scan(mid)[key])<=128:
            lo = mid
        else:
            hi = mid
    left,right = scan(lo)[key],scan(hi)[key]
    check(max(left)<=128<max(right),"first crossing")
    return [hi,max(left),max(right),right.index(max(right))]
