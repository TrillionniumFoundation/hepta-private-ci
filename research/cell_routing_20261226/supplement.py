"""Old frames plus 64 marginals. Conditional counts from at most one added bit."""
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from math import comb
from pathlib import Path
from struct import Struct
import sys
import zlib

import numpy as np

from compact import identity
from construct_eval import check
from fourth_frame import BITS, HEAD, accumulate, decode, encode_counts, source
from prefix import ACTIONS, BASE, require
from reselect_frame import COLS
from reselect_gate import FLEX

SIDE = Struct("<4s32sBB65H")
ASK = Struct("<4s32sBBB20B")


def material(d):
    old = check()[d]["columns"]
    return old,bytes.fromhex(identity(d,old)),len(ACTIONS[d])


def bootstrap(root,d,t):
    old,token,m = material(d)
    sums = np.zeros(BASE-45,dtype=np.int64)
    ids = np.asarray(old)-1
    def rows():
        for x,y in source(root,d,t,COLS):
            sums[:] += x[44:]
            yield x[ids],y
    hist = accumulate(rows())
    body,summary = encode_counts(hist,token,t,m)
    extra = SIDE.pack(b"MRG1",token,t,m,hist[()],*sums)
    return extra+body,dict(frame=len(body),side=len(extra),rows=summary["rows"])


def read_start(d,t,raw):
    old,token,m = material(d)
    require(len(raw)>SIDE.size,"base")
    tag,version,who,labels,n,*sums = SIDE.unpack_from(raw)
    require((tag,version,who,labels)==(b"MRG1",token,t,m) and n>0 and max(sums)<=n, "margins")
    hist = decode(raw[SIDE.size:],token,t,m)
    side = Counter({(k,):v for k,v in zip(FLEX,sums,strict=True)})
    side[()] = n
    require(n==hist[()] and all(side[k,]==hist[i,] for i,k in enumerate(old) if k in FLEX),
            "old marginals")
    return hist,side


def preserved(hist,old,new):
    require(len(old)==len(set(old))==len(new)==len(set(new))==BITS, "order")
    ids = {k:i for i,k in enumerate(new)}
    translate = {i:ids[k] for i,k in enumerate(old) if k in ids}
    out = Counter()
    for key,value in hist.items():
        if all(x>=BITS or x in translate for x in key):
            out[tuple(sorted(x if x>=BITS else translate[x] for x in key))] = value
    return out


def request(d,t,peer,new):
    old,token,m = material(d)
    require(len(new)==len(set(new))==64 and new[:44]==old[:44] and set(new[44:])<=set(FLEX),
            "projection")
    require(len(set(new)-set(old))==1 and t!=peer and t in range(3) and peer in range(3), "peer")
    return ASK.pack(b"ASK1",token,t,peer,m,*new[44:])


def parse(d,t,peer,raw):
    old,_,m = material(d)
    require(len(raw)==ASK.size,"ask")
    new = old[:44]+list(ASK.unpack(raw)[5:])
    require(request(d,t,peer,new)==raw,"request identity")
    add, = set(new)-set(old)
    return new,new.index(add),m


def keys(index,m):
    rest = [k for k in range(BITS) if k!=index]
    for k in range(4):
        for group in combinations(rest,k):
            yield tuple(sorted((*group,index)))
    for label in range(m):
        for k in range(2):
            for group in combinations(rest,k):
                yield (*sorted((*group,index)),BITS+label)


def size(m):
    return sum(comb(BITS-1,j) for j in range(4))+m*BITS


def conditional(rows,index):
    hist = Counter()
    n = 0
    for x,y in rows:
        n += 1
        if not x[index]:
            continue
        active = np.flatnonzero(x).tolist()
        active.remove(index)
        for k in range(4):
            hist.update(tuple(sorted((*p,index))) for p in combinations(active,k))
        for k in range(2):
            hist.update((*sorted((*p,index)),BITS+int(y)) for p in combinations(active,k))
    return n,hist


def encode_patch(raw,peer,rows,hist,index,m):
    seq = np.fromiter((hist[k] for k in keys(index,m)),count=size(m),dtype="<u2")
    require(0<rows<65536 and seq.max()<=rows and len(+hist)==np.count_nonzero(seq),"support")
    head = HEAD.pack(b"ADD1",sha256(raw).digest(),peer,m,rows,int(np.count_nonzero(seq)))
    return head+zlib.compress(seq.tobytes(),level=3)


def reply(root,d,t,peer,raw):
    new,index,m = parse(d,t,peer,raw)
    n,counts = conditional(source(root,d,peer,new),index)
    return encode_patch(raw,peer,n,counts,index,m)


def read_reply(d,t,peer,ask,raw,side):
    new,index,m = parse(d,t,peer,ask)
    require(len(raw)>HEAD.size,"response")
    tag,token,who,labels,n,count = HEAD.unpack_from(raw)
    require((tag,token,who,labels,n)==(b"ADD1",sha256(ask).digest(),peer,m,side[()]),"binding")
    decoder = zlib.decompressobj()
    length = size(m)*2
    body = decoder.decompress(raw[HEAD.size:],length+1)
    require(len(body)==length and decoder.eof and not decoder.unused_data,"response size")
    arr = np.frombuffer(body,dtype="<u2")
    active = side[new[index],]
    require(np.count_nonzero(arr)==count and arr.max()<=active,"support")
    hist = Counter({k:int(v) for k,v in zip(keys(index,m),arr,strict=True) if v})
    require(hist[index,]==active, "marginal")
    for k in range(BITS):
        pair = tuple(sorted({k,index}))
        require(hist[pair]==sum(hist[pair+(BITS+i,)] for i in range(m)), "label mass")
    return hist


def merge(base,requested,responses):
    require(len(requested)==len(set(requested)) and set(responses)==set(requested),"missing reply")
    combined = base.copy()
    for key in requested:
        combined.update(responses[key])
    return combined


def main():
    stage,root,d,peer,out = sys.argv[1:6]
    root,peer,out = Path(root),int(peer),Path(out)
    if stage=="base":
        result,meta = bootstrap(root,d,peer)
    else:
        require(stage=="patch","stage")
        t,ask = int(sys.argv[6]),Path(sys.argv[7]).read_bytes()
        result = reply(root,d,t,peer,ask)
        meta = dict(request=len(ask),response=len(result))
    with out.open("xb") as f:
        f.write(result)
    print(json.dumps(meta))


if __name__=="__main__":
    main()
