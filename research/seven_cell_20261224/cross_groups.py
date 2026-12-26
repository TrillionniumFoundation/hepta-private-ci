"""Reconstruct sufficient statistics after the outcome release. No model selection."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from cross import BASES, Q, grouping, predict
from cross_transfer import SIZE, path
from writers import ensure, identity

SCORE = "a15995d191868186a103c0066430ac686fbe5f082f93c2196a2e3c65bcfe4e6c"
FREEZE = "1249975758b5b7dd5cc5b7e242f5483ec50cc0b02aa72de31a4a4aa2e2f2da02"


def aggregate(data,root):
    meta = (root/"cross_freeze.json").read_bytes()
    ensure(sha256(meta).hexdigest()==FREEZE,"earlier predictions")
    tags = json.loads(meta)["predictions"]
    x = np.loadtxt(path(data,"train"),skiprows=1,delimiter=",",max_rows=800+SIZE,dtype=np.int32)
    q = np.loadtxt(path(data,"test"),skiprows=1,delimiter=",",dtype=np.int32)
    output = []
    for base in BASES:
        words,_ = predict(base,x[:800,1:],x[:800,0],np.concatenate((x[800:,1:],q[:,1:])))
        ensure(identity(words)==tags[base]["all_features"],"features changed")
        h = grouping(words,2)
        correct = words[:,2]==np.concatenate((x[800:,0],q[:,0]))
        records = []
        for b in range(20):
            fields = []
            for start,n in ((512*b,512),(SIZE+500*b,500)):
                row = slice(start,start+n)
                fields.extend(np.bincount(g,minlength=320) for g in (h[row],h[row][correct[row]]))
            records.append(fields)
        output.append(records)
    return np.array(output,dtype="<u2")


def groups(raw):
    a = np.frombuffer(gzip.decompress(raw),dtype="<u2").reshape(2,20,4,320).astype(np.int64)
    n,s,m,z = a.transpose(2,0,1,3)
    ensure((s<=n).all() and (z<=m).all() and (n.sum(-1)==512).all() and (m.sum(-1)==500).all(),
           "block sizes")
    return n,s,m,z


def fit(n,s,q,k):
    gap = s*Q-n*q
    return q+np.sign(gap)*((np.abs(gap)+(n+k-1)//2)//(n+k))


def error(m,z,p):
    return (m-z)*p*p+z*(Q-p)**2


def verify(raw,scores):
    ensure(sha256(scores).hexdigest()==SCORE,"published result")
    records = json.loads(scores)["bases"]
    n,s,m,z = groups(raw)
    q = (np.arange(320)//10%8*Q+3)//7
    for name,k in (("g1",16),("g2",8)):
        pred = fit(n,s,q,k)
        for b,key in enumerate(BASES):
            ensure((pred[b]>=0).all() and (pred[b]<=Q).all(),"prediction support")
            ensure(np.array_equal(error(m[b],z[b],pred[b]).sum(-1),records[key]["blocks"][name]),
                   "published scores")
    return n,s,m,z,q


if __name__=="__main__":
    src,root = map(Path,sys.argv[1:])
    compressed = gzip.compress(aggregate(src,root).tobytes(),mtime=0)
    verify(compressed,(root/"cross_score.json").read_bytes())
    with Path("cross_groups.bin.gz").open("xb") as f:
        f.write(compressed)
    print(len(compressed),sha256(compressed).hexdigest())
