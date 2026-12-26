"""Portable arrays for the locked forests. Only integers and binary64 data on disk."""
from hashlib import sha256
from pathlib import Path

import numpy as np

from meter_source import check
from weekly_enrich import features_for
from weekly_swap import UNIT

NODE = np.dtype([("left","<i4"),("right","<i4"),("key","<i4"),
                 ("threshold","<f8"),("value","<f8")])
TREES = 48


def encode(reg):
    check(len(reg.estimators_)==TREES,"forest size")
    parts = []
    for estimator in reg.estimators_:
        t = estimator.tree_
        a = np.empty(t.node_count,dtype=NODE)
        a["left"] = t.children_left
        a["right"] = t.children_right
        a["key"] = t.feature
        a["threshold"] = t.threshold
        a["value"] = t.value[:,0,0]
        parts.append(a)
    counts = np.asarray([len(t) for t in parts],dtype="<u4")
    return counts.tobytes()+b"".join(t.tobytes() for t in parts)


def load(path,digest,n_features):
    raw = Path(path).read_bytes()
    check(sha256(raw).hexdigest()==digest,"forest identity")
    counts = np.frombuffer(raw,dtype="<u4",count=TREES).tolist()
    check(min(counts)>0 and max(counts)<15000,"node counts")
    offset = 4*TREES
    check(len(raw)==offset+NODE.itemsize*sum(counts),"size")
    seq = []
    for n in counts:
        t = np.frombuffer(raw,dtype=NODE,count=n,offset=offset)
        offset += NODE.itemsize*n
        leaf = t["left"]==-1
        check(np.array_equal(leaf,t["right"]==-1),"one child")
        check(np.all(t["key"][leaf]==-2),"leaf marker")
        check(np.isfinite(t["threshold"]).all() and np.isfinite(t["value"]).all(),"finite")
        k = t["key"][~leaf]
        check(np.all((0<=k)&(k<n_features)),"input column")
        a,b = t["left"][~leaf],t["right"][~leaf]
        check(np.all((np.flatnonzero(~leaf)<a)&(a<b)&(b<n)),"forward edges")
        check(np.array_equal(np.sort(np.concatenate((a,b))),np.arange(1,n)),"tree")
        seq.append(t)
    return seq


def traverse(t,x):
    node = np.zeros(len(x),dtype=np.int32)
    pos = np.arange(len(x))
    while len(pos):
        pos = pos[t["left"][node[pos]]!=-1]
        current = node[pos]
        less = x[pos,t["key"][current]].astype(np.float64)<=t["threshold"][current]
        node[pos] = np.where(less,t["left"][current],t["right"][current])
    return t["value"][node]


def infer(name,forest,design):
    x = features_for(name,design)
    check(x.dtype==np.float32 and np.isfinite(x).all(),"design")
    v = np.stack([traverse(t,x) for t in forest]).mean(axis=0)
    if name.endswith("relative"):
        v *= (1+design[:,0])
    if name!="extra_direct":
        v = v/(1+v)
    check(np.all((0<=v)&(v<=1)),"range")
    return np.rint(v*UNIT).astype(np.int64).reshape(-1,28)
