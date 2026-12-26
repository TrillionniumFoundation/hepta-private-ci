"""Exact learner counts retaining every optional coordinate in its original order."""
from collections import Counter
from itertools import combinations
import json
from math import comb
from pathlib import Path
import sys
import zlib

import numpy as np

from compact import identity
from fourth_frame import FILL, HEAD, ITEM, source
from prefix import ACTIONS, BASE, require

COLS = list(range(1,BASE))
WIDTH = len(COLS)
START = [sum(comb(WIDTH,i) for i in range(d)) for d in range(6)]


def dimension(m):
    return START[5]+m*START[3]


def counts(rows):
    hist = Counter()
    for x,y in rows:
        require(len(x)==WIDTH and np.all((x==0)|(x==1)) and 0<=y<16, "bits")
        ones = (np.flatnonzero(x)+1).tolist()
        for k in range(5):
            hist.update(combinations(ones,k))
        for k in range(3):
            hist.update(p+(BASE+int(y),) for p in combinations(ones,k))
    return hist


def project(hist,cols):
    require(len(cols)==len(set(cols))==64 and set(cols)<=set(COLS), "projection")
    inv = {v:i for i,v in enumerate(cols)}
    out = Counter()
    for key,val in hist.items():
        target = bool(key) and key[-1]>=BASE
        bits = key[:-1] if target else key
        if all(k in inv for k in bits):
            code = tuple(sorted(inv[k] for k in bits))
            if target:
                code += (64+key[-1]-BASE,)
            out[code] = val
    return out


def index(key):
    offset = 0
    if key and key[-1]>=BASE:
        offset = START[5]+(key[-1]-BASE)*START[3]
        key = key[:-1]
    d = len(key)
    return offset+START[d+1]-1-sum(comb(WIDTH-x,d-i) for i,x in enumerate(key))


def unrank(pos):
    suffix = ()
    if pos>=START[5]:
        a,pos = divmod(pos-START[5],START[3])
        suffix = (BASE+a,)
    d = next(i for i in range(5) if pos<START[i+1])
    r = START[d+1]-1-pos
    rev = []
    # Recover descending binomial indices, one per bit.
    bound = WIDTH
    for k in range(d,0,-1):
        lo,hi = k-1,bound
        while hi>lo+1:
            mid = (lo+hi)//2
            if comb(mid,k)<=r:
                lo = mid
            else:
                hi = mid
        rev.append(WIDTH-lo)
        r -= comb(lo,k)
        bound = lo
    require(r==0,"unrank")
    return tuple(rev)+suffix


def pack(hist,token,t,m):
    require(0<hist[()]<=65535, "rows")
    sparse = bytearray()
    dense = np.zeros(dimension(m),dtype="<u2")
    for key,c in sorted(hist.items()):
        sparse += ITEM.pack(*(key+(FILL,)*(4-len(key))),c)
        dense[index(key)] = c
    require(np.count_nonzero(dense)==len(hist),"collision")
    header = HEAD.pack(b"RX01",token,t,m,hist[()],len(hist))
    direct = header+zlib.compress(sparse,level=3)
    ordered = b"RX02"+header[4:]+zlib.compress(dense.tobytes(),level=3)
    smaller = min((direct,ordered),key=len)
    return smaller,dict(rows=hist[()],support=len(hist),frame=len(smaller),
                        dense=HEAD.size+dense.nbytes,dense_z=len(ordered),
                        sparse=HEAD.size+len(sparse),sparse_z=len(direct))


def unpack(raw,token,t,m):
    require(len(raw)>HEAD.size,"empty")
    tag,actual,who,labels,n,count = HEAD.unpack_from(raw)
    require(tag in (b"RX01",b"RX02") and (actual,who,labels)==(token,t,m) and
            0<count<=dimension(m) and n>0, "header")
    decoder = zlib.decompressobj()
    size = count*ITEM.size if tag==b"RX01" else dimension(m)*2
    body = decoder.decompress(raw[HEAD.size:],size+1)
    require(len(body)==size and decoder.eof and not decoder.unused_data, "payload")
    hist = Counter()
    if tag==b"RX02":
        dense = np.frombuffer(body,dtype="<u2")
        require(np.count_nonzero(dense)==count and dense.max()<=n, "support")
        hist = Counter({unrank(int(i)):int(dense[i]) for i in np.flatnonzero(dense)})
    else:
        prev = None
        for row in ITEM.iter_unpack(body):
            key = tuple(v for v in row[:4] if v!=FILL)
            require(key+(FILL,)*(4-len(key))==row[:4] and tuple(sorted(set(key)))==key
                    and (prev is None or key>prev) and 0<row[4]<=n, "row")
            require(not key or key[0]>=1,"coordinate")
            if key and key[-1]>=BASE:
                require(key[-1]<BASE+m and len(key)<=3 and all(x<BASE for x in key[:-1]),"label")
            hist[key] = row[4]
            prev = key
    require(hist[()]==n and len(hist)==count,"total")
    for degree in range(3):
        for p in combinations(COLS,degree):
            require(hist[p]==sum(hist[p+(BASE+a,)] for a in range(m)), "class mass")
    return hist


def worker(folder,d,t,out):
    hist = counts(source(folder,d,t,COLS))
    raw,meta = pack(hist,bytes.fromhex(identity(d,COLS)),t,len(ACTIONS[d]))
    with out.open("xb") as f:
        f.write(raw)
    print(json.dumps(meta))


if __name__=="__main__":
    worker(Path(sys.argv[1]),sys.argv[2],int(sys.argv[3]),Path(sys.argv[4]))
