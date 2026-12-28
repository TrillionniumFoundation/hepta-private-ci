"""Topic only. No intent grants permission to act or send a tool request."""
import csv
from collections import Counter, defaultdict
import hashlib
import io
import json
from pathlib import Path
import re
import sys

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import HashingVectorizer, TfidfVectorizer
from sklearn.pipeline import FeatureUnion
from sklearn.preprocessing import normalize

from moments import native, quantize, solve
from prefix import Q, root
from student.features import cues

HERE = Path(__file__).parent
OID = "404649b80bb5ec57463d7ce7e17bc48e63b01fbc"
LABELS = ("track_order","cancel_order","change_shipping_address")
SENTINELS = ("track_refund","change_order","set_up_shipping_address")
STOP = set("a an i my me he she it that this is in to please can could do you the for of on and with your".split())


def norm(s):
    return " ".join(re.findall("[a-z]+",re.sub(r"\{\{[^{}]*\}\}", " ",s).lower()))


def label(name):
    return LABELS.index(name) if name in LABELS else 3


def signature(s):
    return sorted(set(s.split())-STOP)


def nearby(a,b):
    return 5*len(a&b) >= 4*len(a|b)


def partition(lines):
    raw = defaultdict(set)
    for s,l in lines:
        raw[norm(s)].add(l)
    development,hold = [],[]
    for s, labels in sorted(raw.items()):
        if not s or len(labels)!=1:
            continue
        x = (s, next(iter(labels)))
        (hold if int(root(["service-v1",signature(s)]),16)%3==0 else development).append(x)
    # The length ratio is necessary for Jaccard >= 4/5. Intersect via postings.
    previous = [set(s.split()) for s,_ in development]
    by = defaultdict(list)
    for i,words in enumerate(previous):
        for w in words:
            by[w].append(i)
    keep = []
    for s,l in hold:
        words = set(s.split())
        hits = Counter(i for w in words for i in by[w])
        if not any(9*n >= 4*(len(words)+len(previous[i])) for i,n in hits.items()):
            keep.append((s,l))
    return development,keep,dict(unique=len(raw),conflicts=sum(len(v)>1 for v in raw.values()),
                                 empty=int("" in raw),development=len(development),
                                 before_filter=len(hold),kept=len(keep))


def read(path):
    raw = Path(path).read_bytes()
    if hashlib.sha1(b"blob %d\0"%len(raw)+raw).hexdigest()!=OID:
        raise ValueError("wrong source")
    rows = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    return partition((r["instruction"],r["intent"]) for r in rows)


def basis(train,test):
    char = HashingVectorizer(analyzer="char_wb",ngram_range=(3,5),n_features=64)
    yield "hash",char.transform(train).toarray(),char.transform(test).toarray() if test else None
    vec = FeatureUnion([("words",TfidfVectorizer(ngram_range=(1,2),max_features=8192)),
                        ("chars",TfidfVectorizer(analyzer="char_wb",ngram_range=(3,5),max_features=8192))])
    x = vec.fit_transform(train)
    svd = TruncatedSVD(64,n_iter=7,random_state=24122606).fit(x)
    yield "svd",normalize(svd.transform(x)),normalize(svd.transform(vec.transform(test))) if test else None


def predict(binary,features,w):
    x = np.rint(features*Q).astype(np.int64)
    z = np.c_[x,np.full(len(x),Q)] @ np.asarray(w).T
    exact = np.sign(z)*(np.abs(z)//Q)
    for i in range(0,len(x),1024):
        out = native(binary,dict(rows=w,features=x[i:i+1024].tolist(),encoder=root(["service-v1",OID])))
        if not np.array_equal(exact[i:i+1024],out["logits"]):
            raise ValueError("native logits")
    return np.where((exact==exact.max(axis=1,keepdims=True)).sum(axis=1)==1,exact.argmax(axis=1),3)


def cue(s):
    flags = cues(s)
    return flags.index(1) if sum(flags)==1 else 3


def report(p,y,names):
    p = np.asarray(p)
    table = np.zeros((4,4),int)
    np.add.at(table,(y,p),1)
    hit = table.diagonal()
    return dict(matrix=table.tolist(),accuracy=float(hit.sum()/len(y)),
                recall=(hit/table.sum(axis=1)).tolist(),macro=float(np.mean(hit/table.sum(axis=1))),
                outside_fp=int(table[3,:3].sum()),
                precision=[float(h/n) if n else None for h,n in zip(hit,table.sum(axis=0))],
                confusing_outside={k:np.bincount(p[names==k],minlength=4).tolist() for k in SENTINELS})


def run(path,binary=None):
    dev,ev,stats = read(path)
    labels = np.array([label(l) for _,l in dev])
    buckets = [sorted(np.flatnonzero(labels==k),key=lambda i:root(["prefix-v1",dev[i][0]])) for k in range(4)]
    lock = dict(oid=OID,stats=stats,train=root(dev),code=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                class_counts=list(map(len,buckets)),heads={},representations={})
    trained = []
    for name,x,z in basis([s for s,_ in dev],[s for s,_ in ev] if binary else []):
        lock["representations"][name] = hashlib.sha256(np.rint(x*Q).astype("<i8").tobytes()).hexdigest()
        x = np.c_[np.rint(x*Q)/Q,np.ones(len(x))]
        for quota in (4,16,64,256):
            idx = sum((v[:quota] for v in buckets),[])
            u,v = x[idx],np.eye(4)[labels[idx]]
            h = quantize(solve(u.T @ u,u.T @ v))
            key = f"{name}_{quota}"
            lock["heads"][key] = dict(model=root(h),rows=len(idx))
            trained.append((key,h,z))
    if not binary:
        return lock
    if lock != json.loads((HERE/"freeze.json").read_bytes()):
        raise ValueError("source or head identity")
    y = np.array([label(l) for _,l in ev])
    names = np.array([l for _,l in ev])
    out = dict(outside=report(np.full(len(y),3),y,names),cues=report([cue(s) for s,_ in ev],y,names))
    for k,h,z in trained:
        out[k] = report(predict(binary,z,h),y,names)
    return out


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,indent=2,allow_nan=False))
