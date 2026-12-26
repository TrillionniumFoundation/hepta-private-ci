"""One process per simulated teacher. Private input stays in the local benchmark workspace."""
from collections import Counter
from itertools import combinations
import json
from math import comb
from pathlib import Path
from struct import Struct
import sys
import zlib

import numpy as np

from compact import D, identity
from construct_eval import check as pinned
from prefix import ACTIONS, DOMAINS, HERE, encode, file_bytes, partition, project, require

BITS = D-1
HEAD = Struct("<4s32sBBHI")
ITEM = Struct("<BBBBH")
FILL = 255


def source(folder,d,t,cols):
    require(d in DOMAINS and t in range(3), "peer")
    files = json.loads((HERE/"sources.json").read_bytes())["objects"]
    f = [r for r in files if f"_{d}_" in r["name"]][t]
    data = json.loads(file_bytes(folder,f))
    cuts = partition(d,{task["id"] for task in data["tasks"]})
    keys = set()
    for e in data["simulations"]:
        k = e["task_id"]
        require((k,e["trial"]) not in keys, "identity")
        keys.add((k,e["trial"]))
        if cuts[k][1] != "train" or e["reward_info"]["reward"] != 1:
            continue
        for _,channels,y in project(e,d):
            yield encode(channels)[cols],y
    require(len(keys)==4*len(cuts), "runs")


def accumulate(rows):
    hist = Counter()
    for x,y in rows:
        require(len(x)==BITS and np.all((x==0)|(x==1)) and 0 <= y < 16, "projection")
        ones = np.flatnonzero(x).tolist()
        for k in range(5):
            hist.update(combinations(ones,k))
        for k in range(3):
            hist.update(p+(BITS+int(y),) for p in combinations(ones,k))
    return hist


def keys(m):
    for degree in range(5):
        yield from combinations(range(BITS),degree)
    for a in range(m):
        for degree in range(3):
            for p in combinations(range(BITS),degree):
                yield p+(a+BITS,)


def dimension(m):
    return sum(comb(BITS,k) for k in range(5))+m*sum(comb(BITS,k) for k in range(3))


def encode_counts(hist,token,t,m):
    require(0 < hist[()] <= 65535, "count range")
    rows = bytearray()
    for key,n in sorted(hist.items()):
        rows += ITEM.pack(*(key+(FILL,)*(4-len(key))),n)
    head = HEAD.pack(b"HD04",token,t,m,hist[()],len(hist))
    sparse = head+zlib.compress(bytes(rows),level=3)
    dense = np.fromiter((hist.get(p,0) for p in keys(m)),dtype="<u2",count=dimension(m))
    require(np.count_nonzero(dense)==len(hist), "support")
    full = b"HDD4"+head[4:]+zlib.compress(dense.tobytes(),level=3)
    raw = min((full,sparse),key=len)
    summary = dict(rows=hist[()], support=len(hist), frame=len(raw), sparse_z=len(sparse),
                   codec="dense" if raw is full else "sparse",
                   dense=HEAD.size+dense.nbytes, sparse=HEAD.size+len(rows),
                   dense_z=len(full))
    return raw,summary


def decode(raw,token,t,m):
    require(len(raw)>HEAD.size, "frame")
    magic,actual,who,labels,n,count = HEAD.unpack_from(raw)
    require(magic in (b"HD04",b"HDD4") and (actual,who,labels)==(token,t,m)
            and 0 < count <= dimension(m) and n > 0, "header")
    decoder = zlib.decompressobj()
    size = count*ITEM.size if magic == b"HD04" else dimension(m)*2
    body = decoder.decompress(raw[HEAD.size:],size+1)
    require(len(body) == size and decoder.eof and not decoder.unused_data, "payload")
    if magic == b"HDD4":
        dense = np.frombuffer(body,dtype="<u2")
        require(np.count_nonzero(dense) == count and dense.max() <= n, "support")
        hist = Counter({k:int(v) for k,v in zip(keys(m),dense,strict=True) if v})
    else:
        hist = sparse_records(body,n,m)
    require(hist[()] == n, "number")
    for degree in range(3):
        for p in combinations(range(BITS),degree):
            require(hist[p] == sum(hist[p+(BITS+a,)] for a in range(m)), "class mass")
    return hist


def sparse_records(body,n,m):
    hist = Counter()
    prev = None
    for row in ITEM.iter_unpack(body):
        k = tuple(v for v in row[:4] if v != FILL)
        require(k+(FILL,)*(4-len(k)) == row[:4] and tuple(sorted(set(k))) == k and
                (prev is None or k>prev) and 0<row[4]<=n, "row")
        if k and k[-1] >= BITS:
            require(k[-1] < BITS+m and len(k)<=3 and all(x < BITS for x in k[:-1]), "label")
        hist[k] = row[4]
        prev = k
    return hist


def worker(folder,d,t,out):
    cols = pinned()[d]["columns"]
    token = bytes.fromhex(identity(d,cols))
    hist = accumulate(source(folder,d,t,cols))
    raw,report = encode_counts(hist,token,t,len(ACTIONS[d]))
    with out.open("xb") as stream:
        stream.write(raw)
    print(json.dumps(report,sort_keys=True))


if __name__=="__main__":
    worker(Path(sys.argv[1]),sys.argv[2],int(sys.argv[3]),Path(sys.argv[4]))
