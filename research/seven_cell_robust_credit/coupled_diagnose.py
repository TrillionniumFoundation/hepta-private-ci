"""Post-hoc decomposition. Future best-of-path is a bound, not a deployable policy."""
from collections import Counter
from fractions import Fraction as F
import json
from pathlib import Path
import sys

import numpy as np

from coupled import STEPS, read, score, update
from coupled_check import profile,trajectory
from coupled_inputs import NAMES,source
from coupled_int import Q, W, DELAYS, heads, jacobian, signal
from evaluate import require
from replay import digest, same


def surrogate(train,m):
    u=np.asarray(train)/Q
    mat=np.asarray(m,dtype=float).reshape(1,2,2)/1024
    x,j=trajectory(u,mat)
    _,head,error=profile(u,x)
    grad=(error[:,:,:,None]*j).sum((0,2))[0]
    return x[:,0], j[:,0], head[0], grad


def approximate(train,m,radius):
    # Float path with the same integer proposal lattice and different states,
    # derivatives, readouts and losses. Keep exact +/-1 for the maximum step.
    _,_,_,g=surrogate(train,m)
    return list(map(int,update(m,[F(float(v)) for v in g],radius)))


def monitor(seq,a,b,model):
    cache={}
    def test(m):
        key=tuple(m)
        if key not in cache:
            x=signal(seq,m)
            w=heads(seq[:a],x)
            cache[key]=score(seq,x,w,b)
        return cache[key]
    hold=score(seq,[(0,0)]*len(seq),[0,0],b)
    report={}
    for k in ("full","grid"):
        row=model[k]
        c=[test(m) for m in row["path"]]
        chosen=c[row["choice"]] if row["choice"]>=0 else hold
        report[k]=[chosen,min(*c,hold)]
    f,s=report["full"],report["grid"]
    gap=f[1]-s[1]
    regret=(f[0]-f[1])-(s[0]-s[1])
    same(f[0]-s[0],gap+regret,"identity")
    fields=(f[0]-s[0],gap,regret,f[0]-f[1],s[0]-s[1])
    return dict(zip(("gap","path_floor","regret_difference","full_regret","grid_regret"),fields,strict=True))


def check(root,actions):
    same(read("coupled_lock.json")["lock"],digest(actions),"policies")
    decision=json.loads(actions.read_bytes())
    scores=read("coupled_scores.json")
    totals=[Counter(),Counter()]
    by_source={}
    high=np.zeros(4)
    count=Counter()
    for name in NAMES:
        seq,meta=source(root,name)
        a,b=meta["a"],meta["b"]
        train=seq[:a]
        results=[]
        for i,model in enumerate(decision[name]["parents"]):
            report=monitor(seq,a,b,model)
            results.append({k:float(v) for k,v in report.items()})
            totals[i].update(report)
            path=model["full"]["path"]
            floating=[path[0]]
            for n,step in enumerate(STEPS):
                m=path[n]
                x,j,w,g=surrogate(train,m)
                states=signal(train,m)
                jac=jacobian(train,m,states)
                fixed=np.asarray(heads(train,states))/W
                xi=np.asarray(states)/Q
                ji=np.asarray(jac).transpose(0,2,1)/Q
                ex=np.max(np.abs(xi-x))
                ej=np.max(np.abs(ji-j))
                ew=np.max(np.abs(fixed-w))
                require(ex<=8/Q+1e-13 and ej<=72/Q+1e-12,"propagation")
                correction=np.zeros(4)
                for d,h in enumerate(DELAYS):
                    raw=np.asarray(train)
                    feature=np.asarray(states)[:-h,d]-raw[:-h]
                    pred=np.trunc(feature*fixed[d])
                    res=(pred+raw[:-h]-raw[h:])/Q
                    correction+=np.mean(res[:,None]*fixed[d]*ji[:-h,d,:],0)/2
                high=np.maximum(high,[ex,ej,ew,np.max(np.abs(correction-g))])
                count["directions"]+=1
                count["same_from_same_point"]+=int(approximate(train,m,step)==path[n+1])
                floating.append(approximate(train,floating[-1],step))
            count["replayed_paths"]+=1
            count["identical_path"]+=int(path==floating)
            def value(m):
                _,_,w,_=surrogate(train,m)
                u=np.asarray(seq[:b])/Q
                x=trajectory(u,np.asarray(m,dtype=float).reshape(1,2,2)/1024,False)[0]
                return float(profile(u[a:],x[a:],w[None,:])[0][0])
            choices=[value(m) for m in floating]
            noinfo=sum(
                float(np.mean(((np.array(seq[a+h:b])-np.array(seq[a:b-h]))/Q)**2))/4 for h in DELAYS)
            which=int(np.argmin(choices))
            if min(choices)>=noinfo:
                which=-1
            prior=model["full"]["choice"]
            count["same_slot"]+=int(prior==which)
            count["same_deployed_matrix_or_hold"]+=int(
                (which==prior==-1) or (prior>=0 and which>=0 and path[prior]==floating[which]))
        by_source[name]=results
    summary=[{k:float(v/len(NAMES)) for k,v in row.items()} for row in totals]
    for i,row in enumerate(summary):
        require(abs(row["gap"]-scores["starts"][i]["grid"]["full_delta"])<1e-15,"scores")
    return dict(maximum=dict(zip(("state","eligibility","head","gradient"),high.tolist(),strict=True)),
                changes=count,averages=summary,diagnostic=by_source)


if __name__=="__main__":
    print(json.dumps(check(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
