"""Compare all state partitions at equal observation delays on UCI HAR."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

import numpy as np

from fashion import save
from partition_freeze import BASES, N, archive
from partition_native import CLUSTERS, PARTS, Join
from trace_native import Native, Q, START, add, mix
from writers import ensure, identity

PIN = "360d96580ec6614998552b77239a9d137946452affafd514382cf52e4a2ce9d7"
LAG = 16


def inputs(folder):
    raw = (folder/"partition_freeze.json").read_bytes()
    ensure(sha256(raw).hexdigest()==PIN,"frozen before evaluation")
    states = {}
    with np.load(folder/"sensor.npz",allow_pickle=False) as f:
        for base in BASES:
            state = {}
            for k,key in json.loads(raw)["streams"][base]["keys"].items():
                a = f[base+"_"+k]
                ensure(a.dtype==np.dtype("<i8") and a.shape==(N,) and identity(a)==key,"features")
                state[k] = a.tolist()
            states[base] = state
    return states


def smooth(pred,totals):
    s = np.array(totals,dtype=np.int64)
    weights = np.exp(-.5*((s-s.min())/Q**2))
    return round(float(np.dot(weights,pred)/weights.sum()))


def trial(x,src,lib):
    start = time.monotonic_ns()
    native,join = Native(lib),Join(lib)
    atom = [START]*4
    direct = [START]*16
    count = [[0,0] for _ in range(32)]
    total = [0]*15
    y = []
    expert,leader,soft,uniform,empirical = [],[],[],[],[]
    for t in range(N+LAG):
        if t>=LAG:
            i = t-LAG
            label = int(src.readline())-1
            ensure(len(y)==i and 0<=label<6,"released feedback")
            h = int(x["guess"][i]==label)
            y.append(h)
            q,c,v = (x[k][i] for k in ("raw","g2","view"))
            atom[v] = native.step(atom[v],q,c,h)
            for mask in range(1,16):
                if mask & (1<<v):
                    direct[mask] = add(direct[mask],q,c,h)
            bucket = count[v*8+x["votes"][i]]
            bucket[0] += 1
            bucket[1] += h
            for j,value in enumerate(expert[i]):
                total[j] += (value-Q*h)**2
        if t>=N:
            continue
        ensure(len(y)==max(0,t-LAG+1),"causality")
        q,c,v = (x[k][t] for k in ("raw","g2","view"))
        n,s = count[v*8+x["votes"][t]]
        empirical.append((16*q+s*Q+(16+n)//2)//(16+n))
        cache = join.active(v,atom)
        preds = {}
        for key,state in cache.items():
            ensure(state==direct[key],"same feedback after change")
            preds[key] = native.predict(state,q,c)[0]
        row = [preds[CLUSTERS[name][v]] for name in PARTS]
        leader.append(total.index(min(total)))
        uniform.append(round(sum(row)/len(row)))
        soft.append(smooth(row,total))
        expert.append(row)
    ensure(len(y)==N and not src.readline(),"drained")
    elapsed = time.monotonic_ns()-start
    rows = np.array(expert,dtype=np.int64)
    losses = (rows-Q*np.array(y)[:,None])**2
    released = np.zeros_like(losses)
    released[LAG:] = losses.cumsum(0)[:-LAG]
    ensure(np.array_equal(released.argmin(1),leader) and
           np.array_equal(losses.sum(0),total),"all leader choices")
    bill = dict(active_hia=dict(add=native.updates,merge=join.calls,predict=native.predictions),
                released_expert_scores=N*15,logical_predictions=N*15,physical_predictions=N*8,
                trace_bytes=96,cumulative_expert_bytes=15*8,observed_ns=elapsed)
    ensure((native.updates,join.calls,native.predictions)==(3*N,21*N,8*N),"usage")
    return summarize(x,rows,leader,soft,uniform,empirical,np.array(y),bill)


def summarize(x,expert,leader,soft,uniform,empirical,y,bill):
    streams = {k:np.array(x[k]) for k in ("raw","initial","g1","g2")}
    streams.update(equal=(streams["raw"]+streams["g2"]+1)//2,empirical=np.array(empirical),
                   uniform=np.array(uniform),smooth=np.array(soft),
                   discrete=expert[np.arange(N),leader])
    streams.update({k:expert[:,i] for i,k in enumerate(PARTS)})
    blocks = {k:np.add.reduceat((v-y*Q)**2,np.arange(0,N,256)).tolist() for k,v in streams.items()}
    totals = {k:sum(v) for k,v in blocks.items()}
    expected = ["raw","initial","g1","g2","equal","empirical","smooth","uniform","0000","0123"]
    gains = {k:totals[k]-totals["discrete"] for k in expected}
    switches = sum(a!=b for a,b in zip(leader,leader[1:]))
    moved = sum(expert[t,leader[t]]!=expert[t,leader[t-1]] for t in range(1,N))
    best = min(PARTS,key=totals.get)
    ids = [PARTS[k] for k in leader]
    return dict(passed=switches>0 and min(gains.values())>0,blocks=blocks,
                means={k:v/(N*Q**2) for k,v in totals.items()},correct=int(y.sum()),bill=bill,
                best_fixed=best,switches=switches,different_choice_probabilities=int(moved),
                winners=dict(Counter(ids)),active_groups=dict(Counter(len(set(k)) for k in ids)),
                positive_groups={k:sum(v>u for v,u in zip(blocks[k],blocks["discrete"],strict=True))
                                 for k in expected},decisions=identity(leader),
                cumulative_vs_best=(totals["discrete"]-totals[best])/Q**2,
                headroom_per_switch=gains["0000"]/(Q**2*switches) if switches else None)


if __name__=="__main__":
    root,file,lib,out = map(Path,sys.argv[1:])
    states = inputs(root)
    results = {}
    with archive(file) as z:
        for b,stream in states.items():
            with z.open("UCI HAR Dataset/test/y_test.txt") as data:
                results[b] = trial(stream,data,lib)
            r = results[b]
            print(b,r["passed"],r["switches"],r["best_fixed"],r["headroom_per_switch"])
            print({k:round(v,7) for k,v in r["means"].items() if k in
                   ("0000","0123","discrete","smooth","uniform","g1","g2","empirical","raw")})
    save(out,dict(freeze=PIN,n=N,streams=results,passed=all(r["passed"] for r in results.values())))
