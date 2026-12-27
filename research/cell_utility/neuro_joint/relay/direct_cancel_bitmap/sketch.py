"""Bounded category bitmaps carried alongside the original count frame."""
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from struct import pack,unpack
from ..direct_repeated.study import check
from ..direct_cancel_read.task import digest
from ..direct_cancel_cells.model import key,category,packet,parse
from ..direct_cancel_graph.edges import merge,summarize,transfer,PERIODS


WIDTHS = (32,128,512)
SEEDS = tuple(range(16))
TYPES = ("estimated","raw","scoped")
FIELDS = tuple((p,j) for p in PERIODS for j in range(3))


def bucket(pair,m,seed,index):
    flight,day = pair
    scope = "shared" if index is None else "party"+str(index)
    label = f"cancel-bitmap-v1/{seed}/{scope}/{len(flight)}/{flight}/{day}"
    return int.from_bytes(digest(label)[:4],"big")%m


def active(counts,m):
    return [(p,j) for p,j in FIELDS if 0<counts[p][j]<=m]


def build(observations,m,seed,index):
    counts = summarize(observations)
    bits = {pos:0 for pos in active(counts,m)}
    for pair,status in observations.items():
        _,date = pair
        pos = key(date,"period"),category(status)
        if pos in bits:
            bits[pos] |= 1<<bucket(pair,m,seed,index)
    return counts,bits


def combine(a,b,m):
    counts = merge([a[0],b[0]])
    bits = {pos:a[1].get(pos,0)|b[1].get(pos,0) for pos in active(counts,m)}
    return counts,bits


def encode(msg,m):
    counts,bits = msg
    positions = active(counts,m)
    check(set(bits)==set(positions),"bitmap fields")
    data = packet("period",0,{"period":counts})
    return data+b"".join(bits[pos].to_bytes(m//8,"big") for pos in positions)


def decode(data,m):
    check(m in WIDTHS and len(data)>=34,"width or frame")
    counts = parse("period",0,data[:34])
    check(set(counts)==set(PERIODS),"periods")
    positions = active(counts,m)
    k = m//8
    check(len(data)==34+k*len(positions),"frame length")
    values = {}
    for i,(p,j) in enumerate(positions):
        value = int.from_bytes(data[34+i*k:34+(i+1)*k],"big")
        check(1<=value.bit_count()<=counts[p][j],"occupied")
        values[p,j] = value
    return counts,values


@lru_cache(maxsize=4096)
def mean(m,d):
    return m*(1-F(m-1,m)**d)


def estimate(m,occupied,count,n,raw=False):
    check(1<=occupied<=count<=m and n>=1,"limits")
    first = max(occupied,(count+n-1)//n)
    if raw:
        return first
    left,right = first,count
    while left<right:
        mid = (left+right)//2
        if mean(m,mid)<occupied:
            left = mid+1
        else:
            right = mid
    return min((max(first,left-1),left),key=lambda d:abs(mean(m,d)-occupied))


def project(msg,m,n,raw):
    counts,values = msg
    data = {k:list(v) for k,v in counts.items()}
    for (p,j),mask in values.items():
        data[p][j] = estimate(m,mask.bit_count(),counts[p][j],n,raw)
    return {k:tuple(v) for k,v in data.items()}


def reduce(local,m,seed,mode,stamp):
    n = len(local)
    check(n>=2 and m in WIDTHS and mode in TYPES and seed in SEEDS,"arm")
    work = [build(v,m,seed,i if mode=="scoped" else None) for i,v in enumerate(local)]
    ledger = Counter()
    for child in range(n-1,0,-1):
        parent = (child-1)//2
        request = pack(">I",stamp+child)
        response = request+encode(work[child],m)
        tag, = unpack(">I",response[:4])
        check(tag==stamp+child,"reply")
        row = decode(response[4:],m)
        check(row==work[child],"recovery")
        receipt = pack(">I",tag)
        check(receipt==request,"receipt")
        ledger["up"] += len(request)+len(response)+len(receipt)
        ledger["sketches"] += len(row[1])
        work[parent] = combine(work[parent],row,m)
    result = project(work[0],m,n,mode=="raw")
    tables = [result]
    for i in range(1,n):
        table,cost = transfer(tables[(i-1)//2],stamp+n+i)
        check(table==result,"broadcast")
        tables.append(table)
        ledger["down"] += cost
    ledger["wire"] = ledger["up"]+ledger["down"]
    check(ledger["wire"]==92*(n-1)+ledger["sketches"]*(m//8),"accounting")
    return result,work[0],dict(ledger)