"""A separate process re-fits all descendants using just the surviving input bundle."""
import sys
from pathlib import Path

import torch
from torch.nn import functional as F

from collapse import demand
from collapse_trial import SEEDS, SCALES, save, record
from edit_trial import h, features, body, head
from edit_solve import stats, solve


def recompute(inputs,model):
    allow=[]
    fit=[]
    occupied=set()
    for block in inputs:
        first=block[:32]
        occupied.update(tuple(x.tolist()) for x in first)
        fit.append(features(model,first)[0])
    counts=[]
    for block in inputs:
        seen=occupied.copy()
        keep=[]
        for r in block[32:]:
            key=tuple(r.tolist())
            if key not in seen:
                seen.add(key)
                keep.append(r)
        counts.append(len(keep))
        allow.append(features(model,torch.stack(keep))[0] if keep else None)
    return fit,allow,counts


def route(n,w,d,allow):
    rank=[]
    for v in allow:
        if v is None:
            rank.append([0.0]*len(d))
        else:
            x,y=v
            rank.append([float(F.cross_entropy(x@(w+u),y)) for u in d])
    graph={"fixed":[],"learned":[]}
    for i in range(len(d)):
        group=i//n
        graph["fixed"].append([((group+j)%3)*n+i%n for j in (1,2)])
        row=rank[group]
        used={group}
        chosen=[]
        for _,j in sorted((score,j) for j,score in enumerate(row)):
            if j//n not in used:
                used.add(j//n)
                chosen.append(j)
        demand(len(chosen)==2,"selection")
        graph["learned"].append(chosen)
    return rank,graph


def advance(start,local,graph):
    # Histories indexed by sender, each entry stamped at the event's completion.
    n=len(graph)
    history=[[(0,torch.zeros_like(local[i]) if start is None else start[i//2])] for i in range(n)]
    for t in range(n*12):
        i=(t//n+t)%n
        pair=[]
        for j in graph[i]:
            read=max(0,t-(t+3*i+5*j)%4)
            pair.append(next(x for stamp,x in reversed(history[j]) if stamp<=read))
        next_state=local[i]/2+(pair[0]+pair[1])/4
        history[i].append((t+1,next_state))
    return torch.stack([row[-1][1] for row in history])


def rerun(seed,blocks,targets):
    model,_=h.io.load_baseline(h.layers,h.baseline_dir,seed,h.spec)
    w=head(model)
    initial=body(model)
    fit,allow,counts=recompute(blocks,model)
    z={"fixed":None,"learned":None}
    stages=[]
    for n in SCALES:
        size=32*64//n
        d=torch.stack([solve(stats(x[i:i+size],y[i:i+size],w)) for x,y in fit
                       for i in range(0,len(y),size)])
        rank,graph=route(n,w,d,allow)
        for key in z:
            z[key]=advance(z[key],d,graph[key])
        stages.append(record(n,d,rank,graph,z,model,w,targets))
    demand(body(model)==initial and torch.equal(w,head(model)),"immutability")
    return dict(usable=counts,levels=stages)


def main(repo,private,elf,only,folder):
    h.setup(repo,private,elf)
    blocks,targets=torch.load(only,map_location="cpu",weights_only=True)
    demand(len(blocks)==3 and all(t.shape==(48,65) for t in blocks) and
           [tuple(t.shape) for t in targets]==[(11,65),(13,65)],"bundle")
    folder.mkdir(mode=0o700)
    for seed in SEEDS:
        save(folder/f"run_{seed}.json",rerun(seed,blocks,targets))
        print("independent",seed,flush=True)


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
