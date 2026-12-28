"""Precompute the common sensor stream without reading test labels."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np

from cross import HERE, Kernel, Q, local_fit
from fashion import save
from mnist import classify
from writers import ensure, identity

ZIP = "2045e435c955214b38145fb5fa00776c72814f01b203fec405152dac7d5bfeb0"
PREVIOUS = "1249975758b5b7dd5cc5b7e242f5483ec50cc0b02aa72de31a4a4aa2e2f2da02"
BASES = {"time":slice(0,265),"frequency":slice(265,554)}
S = 12*512
N = 2947


def archive(file):
    ensure(sha256(file.read_bytes()).hexdigest()==ZIP,"UCI input")
    return ZipFile(file)


def load(z,split,prefix):
    with z.open(f"UCI HAR Dataset/{split}/{prefix}_{split}.txt") as f:
        if prefix=="y":
            y = np.loadtxt(f,dtype=np.int64)-1
            ensure(y.min()==0 and y.max()==5,"class")
            return y
        raw = np.loadtxt(f)
        ensure(raw.shape==(7352 if split=="train" else N,561) and np.abs(raw).max()<1.01,"features")
        return np.rint(raw*1024).astype(np.int64)


def prepare(lib,dataset,output):
    old = (HERE/"cross_freeze.json").read_bytes()
    ensure(sha256(old).hexdigest()==PREVIOUS,"programs")
    rules = json.loads(old)["rule_ids"]
    operator = Kernel(lib)
    with archive(dataset) as z:
        x = np.concatenate((load(z,"train","X")[:800+S],load(z,"test","X")))
        y = load(z,"train","y")[:800+S]
    view = np.arange(S+N)%4
    frozen,ids = {},{}
    for name,region in BASES.items():
        f = x[:,region]
        j = np.arange(f.shape[1])
        masks = (j>=0,j<len(j)//2,j>=len(j)//2,j%2==0)
        checks = 0
        hist = np.zeros((len(view),10),dtype=np.int64)
        for i,m in enumerate(masks):
            hist[view==i],n = classify(f[:800],y[:800],f[800:][view==i],m)
            checks += n
        ensure((hist.sum(1)==7).all(),"votes")
        words = np.stack((view,hist.max(1),hist.argmax(1)),axis=1)
        target = words[:S,2]==y[800:]
        v,t,c = words[S:].T
        fields = dict(view=v,votes=t,guess=c,raw=(t*Q+3)//7)
        costs = {}
        for k in ("initial","g1","g2"):
            start = operator.calls
            outputs = []
            for i in range(12):
                cal = slice(i*512,(i+1)*512)
                query = words[S+i*256:S+(i+1)*256]
                ensure(len(query)==(256 if i<11 else 131) and query[0,0]==0,"block")
                outputs.append(local_fit(words[cal],target[cal],*rules[k],query,operator))
            fields[k] = np.concatenate(outputs)
            costs[k] = operator.calls-start
        ids[name] = dict(distances=checks,costs=costs,keys={k:identity(v) for k,v in fields.items()})
        frozen.update({name+"_"+k:v.astype("<i8") for k,v in fields.items()})
    with (output/"sensor.npz").open("xb") as fp:
        np.savez(fp,**frozen)
    return dict(data=ZIP,selection=PREVIOUS,streams=ids,n=N)


if __name__=="__main__":
    libs,path,dest = map(Path,sys.argv[1:])
    out = dest/"partition_freeze.json"
    save(out,prepare(libs,path,dest))
    print(sha256(out.read_bytes()).hexdigest())
