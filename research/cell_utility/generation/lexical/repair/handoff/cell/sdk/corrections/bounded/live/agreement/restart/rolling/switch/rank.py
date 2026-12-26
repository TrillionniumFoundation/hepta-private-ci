"""Losslessly rank a bounded subset of five smoothed Q24 scores. No training rows required."""
from bisect import bisect_left
from fractions import Fraction
from math import gcd
from time import perf_counter_ns, process_time_ns

Q = 1 << 24
LAST = 1073


def check(condition):
    if not condition:
        raise ValueError("outside bounded profile")


def tables():
    phi = list(range(LAST+1))
    phi[1] = 0
    for p in range(2, LAST+1):
        if phi[p] == p:
            for j in range(p, LAST+1, p):
                phi[j] -= phi[j]//p
    cumulative = phi.copy()
    for i in range(2, LAST+1):
        cumulative[i] += cumulative[i-1]
    ends = {}
    for bound in (21,1075):
        cuts = ends[bound] = [0,0]
        for d in range(2,bound-1):
            cuts.append(cuts[-1]+phi[d]*cumulative[bound-d])
    return cumulative, ends


start, cpu = perf_counter_ns(),process_time_ns()
TOTAL, CUTS = tables()
PREPARE = dict(ns=perf_counter_ns()-start, cpu_ns=process_time_ns()-cpu)
AB, CD = CUTS[21][-1], CUTS[1075][-1]
SIZE = TOTAL[19]*AB*CD
check(2**52 < SIZE <= 2**53)


def rounded(p,d):
    return (p*Q+d//2)//d


def fraction(q):
    check(type(q) is int and 0 < q < Q)
    reduced = Fraction(q,Q).limit_denominator(LAST)
    p,d = reduced.numerator,reduced.denominator
    check(0 < p < d and rounded(p,d) == q)
    return p,d


def local(pair):
    p,d = pair
    return sum(gcd(i,d) == 1 for i in range(1,p))


def ordinary(pair):
    return TOTAL[pair[1]-1]+local(pair)


def double(x,y,bound):
    d = x[1]
    check(d+y[1] <= bound)
    return CUTS[bound][d-1]+local(x)*TOTAL[bound-d]+ordinary(y)


def rank(q):
    first,a,b,c,d = map(fraction,q)
    check(first[1] <= 19)
    return (ordinary(first)*AB+double(a,b,21))*CD+double(c,d,1075)


def at(d,i):
    for p in range(1,d):
        if gcd(p,d) == 1:
            if not i:
                return rounded(p,d)
            i -= 1
    raise ValueError("bad numerator")


def single(index):
    d = bisect_left(TOTAL,index+1)
    return at(d,index-TOTAL[d-1])


def split(index,bound):
    cuts = CUTS[bound]
    d = bisect_left(cuts,index+1)
    i,j = divmod(index-cuts[d-1],TOTAL[bound-d])
    return at(d,i), single(j)


def unrank(index):
    check(type(index) is int and 0 <= index < SIZE)
    high,cd = divmod(index, CD)
    first,ab = divmod(high,AB)
    return [single(first),*split(ab,21),*split(cd,1075)]


def flag_index(packet):
    i = 1
    while i < len(packet) and packet[i] >= 128:
        i += 1
    check(i+2 < len(packet))
    return i+2


def pack(packet):
    if packet[:1] != b"B":
        return packet
    i = flag_index(packet)
    flags = packet[i]
    check(flags < 64)
    if flags & 32:
        return packet
    check(len(packet) >= i+16)
    values = packet[-15:]
    try:
        index = rank([int.from_bytes(values[j:j+3],"big") for j in range(0,15,3)])
    except ValueError:
        return packet
    return packet[:i]+bytes([flags|64])+packet[i+1:-15]+index.to_bytes(7,"big")


def unpack(packet):
    if packet[:1] != b"B":
        return packet
    i = flag_index(packet)
    flags = packet[i]
    if flags & 64:
        check(flags < 96 and len(packet) >= i+8)
        q = unrank(int.from_bytes(packet[-7:],"big"))
        values = b"".join(x.to_bytes(3,"big") for x in q)
        return packet[:i]+bytes([flags-64])+packet[i+1:-7]+values
    return packet
