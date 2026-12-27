"""Estimate the number of globally distinct observations using signed local totals."""
from fractions import Fraction as F
from math import comb
from struct import pack,unpack
from ..direct_repeated.study import check
from ..direct_cancel_graph.edges import PERIODS,transfer


NAMES = ("dense","full","half","second","third","cap")
LIMIT = 3320
CELLS = (8,32)
SEEDS = tuple(range(16))
HEADER = ">BBBHH"


def value(n,v,mode):
    check(n>=2 and v>=0 and mode in NAMES,"mode")
    if mode=="dense":
        return int(v>0)
    if mode in ("second","third"):
        return v-n*comb(v,2)+(n*n*comb(v,3) if mode=="third" else 0)
    r = n if mode!="half" else n//2
    exp = min(v,2) if mode=="cap" else v
    return (1-(1-r)**exp)//r


def moments(n,r,k):
    a = 1-F(r,n)
    b = 1+F(r*r-2*r,n)
    c = 1-F(2*r,n)
    return F(n,r)*(1-a**k),F(n,r*r)*(b**k+(n-1)*c**k-n*a**(2*k))


def width(values):
    return max(3,max(((x if x>=0 else ~x).bit_length()+8)//8 for x in values))


def encode(values,n,mode):
    check(len(values)==9 and n in CELLS and mode in NAMES,"shape")
    w = width(values)
    check(w<=256,"out of range")
    data = pack(HEADER,1,n,NAMES.index(mode),w,0)
    return data+b"".join(v.to_bytes(w,"big",signed=True) for v in values)


def decode(data,n,mode):
    check(len(data)>=7 and n in CELLS and mode in NAMES,"arguments")
    version,size,m,w,z = unpack(HEADER,data[:7])
    check((version,size,m,z)==(1,n,NAMES.index(mode),0),"header")
    check(3<=w<=256 and len(data)==7+9*w,"length")
    values = [int.from_bytes(data[j:j+w],"big",signed=True) for j in range(7,len(data),w)]
    check(width(values)==w,"canonical")
    return values


def exchange(local,mode,stamp):
    n = len(local)
    check(n in CELLS and all(len(row)==9 for row in local),"parties")
    work = [list(t) for t in local]
    wire,extra,largest = 0,0,3
    for i in range(n-1,0,-1):
        parent = (i-1)//2
        request = pack(">I",stamp+i)
        reply = request+encode(work[i],n,mode)
        index, = unpack(">I",reply[:4])
        check(index==stamp+i,"index")
        v = decode(reply[4:],n,mode)
        check(v==work[i],"recovery")
        receipt = pack(">I",index)
        check(request==receipt,"receipt")
        wire += len(request)+len(reply)+len(receipt)
        largest = max(largest,width(v))
        extra += width(v)-3
        work[parent] = [a+b for a,b in zip(work[parent],v,strict=True)]
    raw = work[0]
    check(raw==[sum(col) for col in zip(*local,strict=True)],"reduction")
    counts = [min(LIMIT,max(0,x)) for x in raw]
    result = {p:tuple(counts[3*j:3*j+3]) for j,p in enumerate(PERIODS)}
    delivery = [result]
    for i in range(1,n):
        table,size = transfer(delivery[(i-1)//2],stamp+n+i)
        check(table==result,"table")
        wire += size
        delivery.append(table)
    check(wire==92*(n-1)+9*extra,"wire")
    return result,raw,wire,largest
