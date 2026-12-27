"""Causal calibration inputs for pen trajectories. Never parse outcome column on test."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from cross import HERE, Kernel, Q, local_fit
from cross_transfer import PIN
from fashion import save
from mnist import classify
from writers import ensure, identity

DATA = dict(tra="e2b9eb9f0d0467e2b64a4816a3420edf2b8043447576f4b84337aba44a9f97d3",
            tes="8bd03229c5c5291fefe43e45465dd948d2645bf23328b9d993e0b777666b2015")
BASES = ("absolute","relative")
SPLIT = 13*512
N = 3498


def source(folder,ext):
    f = folder/("pendigits."+ext)
    ensure(sha256(f.read_bytes()).hexdigest()==DATA[ext],"pen data")
    return f


def calibrated(libs,folder,destination):
    previous = json.loads((HERE/"cross_freeze.json").read_bytes())
    ensure(previous["selection"]==PIN and previous["rule_ids"]["g2"]==[2,4],"reuse G2")
    kernel = Kernel(libs)
    train = np.loadtxt(source(folder,"tra"),delimiter=",",dtype=np.int64,max_rows=SPLIT+800)
    test = np.loadtxt(source(folder,"tes"),delimiter=",",dtype=np.int64,usecols=range(16))
    ensure(train.shape==(SPLIT+800,17) and test.shape==(N,16),"dimensions")
    data = np.concatenate((train[:,:16],test))
    y = train[:,16]
    ensure(data.min()>=0 and data.max()<=100 and y.min()>=0 and y.max()<=9,"range")
    idx = np.arange(16)
    masks = (idx>=0,idx<8,idx>=8,idx%2==0)
    view = np.arange(SPLIT+N)%4
    records,snapshots = {},{}
    for base in BASES:
        x = data if base=="absolute" else data-np.tile(data[:,:2],(1,8))
        hist = np.empty((len(view),10),dtype=np.int64)
        checks = 0
        for i,mask in enumerate(masks):
            hist[view==i],count = classify(x[:800],y[:800],x[800:][view==i],mask)
            checks += count
        words = np.stack((view,hist.max(1),hist.argmax(1)),axis=1)
        right = words[:SPLIT,2]==y[800:]
        views,top,guess = words[SPLIT:].T
        all_methods = dict(view=views,votes=top,guess=guess,raw=(top*Q+3)//7)
        costs = {}
        for k in ("initial","g1","g2"):
            start = kernel.calls
            pieces = []
            for b in range(13):
                rows = slice(b*512,(b+1)*512)
                future = words[SPLIT+288*b:SPLIT+288*(b+1)]
                ensure(future[0,0]==0 and len(future)==(288 if b<12 else 42),"partition")
                pieces.append(local_fit(words[rows],right[rows],*previous["rule_ids"][k],future,kernel))
            all_methods[k] = np.concatenate(pieces)
            costs[k] = kernel.calls-start
        for k,a in all_methods.items():
            snapshots[base+"_"+k] = a.astype("<i8")
        records[base] = dict(integer_distances=checks,hia=costs,
                             ids={k:identity(a) for k,a in all_methods.items()})
    with (destination/"trace_inputs.npz").open("xb") as f:
        np.savez(f,**snapshots)
    return dict(source=DATA,programs=PIN,streams=records,n=N,train_used=800+SPLIT)


if __name__=="__main__":
    libs,data,out = map(Path,sys.argv[1:])
    receipt = calibrated(libs,data,out)
    save(out/"trace_freeze.json",receipt)
    print(sha256((out/"trace_freeze.json").read_bytes()).hexdigest())
