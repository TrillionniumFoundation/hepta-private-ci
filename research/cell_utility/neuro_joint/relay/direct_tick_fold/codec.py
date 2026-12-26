"""Rank and colex encoding per teacher stream and ordered pending list."""
from math import comb
from ..direct_repeated.study import check


MAX = 152


def validate(n,items):
    check(0<=n<=MAX and len(items)<=n,"outstanding count")
    last = -1
    for i,z in items:
        check(last<i<n and z in (0,1),"noncanonical responses")
        last = i


def size(n,k):
    check(0<=k<=n<=MAX,"batch size")
    return ((comb(n,k)*(1<<k)-1).bit_length()+7)//8


def pack(n,items,batch):
    validate(n,items)
    k = len(items)
    if batch:
        rank = sum(comb(v,j+1) for j,(v,z) in enumerate(items))
        labels = sum(z<<j for j,(v,z) in enumerate(items))
        return bytes([k])+((rank<<k)+labels).to_bytes(size(n,k),"big")
    payload = bytearray()
    for i,z in items:
        v = 2*i+z
        if v>=254:
            payload.append(254)
            v -= 254
        payload.append(v)
    payload.append(255)
    return bytes(payload)


def unpack(n,raw,batch):
    check(raw and 0<=n<=MAX,"empty frame")
    if batch:
        k = raw[0]
        check(len(raw)==1+size(n,k),"length")
        v = int.from_bytes(raw[1:],"big")
        rank = v>>k
        check(rank<comb(n,k),"range or nonzero padding")
        items = []
        i = n-1
        for j in reversed(range(k)):
            while comb(i,j+1)>rank:
                i -= 1
            rank -= comb(i,j+1)
            items.append((i,(v>>j)&1))
            i -= 1
        items.reverse()
    else:
        check(raw[-1]==255,"marker")
        i,items = 0,[]
        while i<len(raw)-1:
            value = raw[i]
            i += 1
            check(value!=255,"extra marker")
            if value==254:
                check(i<len(raw)-1 and raw[i]<50,"invalid escape")
                value += raw[i]
                i += 1
            items.append(divmod(value,2))
    validate(n,items)
    return items
