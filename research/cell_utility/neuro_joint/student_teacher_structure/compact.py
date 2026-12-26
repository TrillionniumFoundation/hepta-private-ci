"""Two bytes for any histogram of 32 events over a fixed five-symbol projection."""
from bisect import bisect_right
from math import comb

from ..student_teacher_empirical import evaluate as prev

p,m,t,check = prev.p,prev.m,prev.t,prev.check
CAP = m.B
LIMIT = comb(CAP+4,4)
BARS = tuple(tuple(comb(j,i+1) for j in range(CAP+4)) for i in range(4))


def pack(h):
    check(len(h)==5 and all(type(x)==int and 0<=x<=CAP for x in h) and sum(h)==CAP)
    cursor = value = 0
    for j in range(4):
        cursor += h[j]
        value += BARS[j][cursor]
        cursor += 1
    check(0<=value<LIMIT)
    return value.to_bytes(2,"little")


def unpack(raw):
    check(len(raw)==2)
    value = int.from_bytes(raw,"little")
    check(0<=value<LIMIT)
    right = CAP+4
    h = [0]*5
    for j in range(3,-1,-1):
        cut = bisect_right(BARS[j],value,0,right)-1
        h[j+1] = right-cut-1
        right = cut
        value -= BARS[j][cut]
    h[0] = right
    check(value==0 and sum(h)==CAP and min(h)>=0)
    return tuple(h)


def verify():
    check(CAP==32 and LIMIT==58905)
    restored = 0
    for j in range(65536):
        code = j.to_bytes(2,"little")
        if j<LIMIT:
            hist = unpack(code)
            check(pack(hist)==code)
            prior = m.x.codec.pack(m.r.MODEL,hist,0)
            check(m.r.restore(prior)==hist)
            restored += 1
        else:
            try:
                unpack(code)
            except ArithmeticError:
                continue
            raise ArithmeticError("accepted unallocated compact word")
    return dict(words=restored,unused=65536-restored,bits=(LIMIT-1).bit_length())
