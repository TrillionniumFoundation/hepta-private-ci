"""Depth contraction retains both root groups. No statistics are needed to compute a plan."""
from functools import lru_cache
from struct import Struct

N=24
IDS=tuple(range(1,N+1))
RELAY=tuple(range(3,12))
MASKS=tuple(range(1<<len(RELAY)))
WORD=Struct("<H")
ALL=(0,*IDS)


def check(valid):
    if not valid:
        raise ArithmeticError("invalid contraction")


def skipped(mask):
    check(type(mask) is int and 0<=mask<len(MASKS))
    return frozenset(i for i in RELAY if mask&(1<<(i-3)))


def code(mask):
    skipped(mask)
    return WORD.pack(mask)


def decode(raw):
    value,=WORD.unpack(raw)
    skipped(value)
    return value


@lru_cache(None)
def route(mask):
    omit=skipped(mask)
    parent=[None]
    kids=[[] for _ in ALL]
    paths=[()]
    groups=[{i} if i else set() for i in ALL]
    for i in IDS:
        j=(i-1)//2
        while j in omit:
            j=(j-1)//2
        parent.append(j)
        kids[j].append(i)
        paths.append((i,*paths[j]))
    for i in reversed(IDS):
        groups[parent[i]].update(groups[i])
    check(kids[0]==[1,2] and (len(groups[1]),len(groups[2]))==(15,9))
    return tuple(parent),tuple(tuple(x) for x in kids),tuple(paths),tuple(map(frozenset,groups))
