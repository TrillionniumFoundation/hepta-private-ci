"""Independent prediction and paired-outcome replay using the frozen WIDE inputs."""
from collections import Counter
from fractions import Fraction
from math import comb
from pathlib import Path
import sys

import numpy as np

from massive_data import checked
from massive_panel import digest,require
from wide_choose import cases

HOLD="746167eeea63ca6f750698184fbcb8199258e4405fc43bfb79a1188aca85a927"
RESULT="be2c3b5543008433660345dd6af0c4753d303496fa180e2c0292e48e36a6bd2f"


def recover(u,y,p,x,config):
    # For the five selected models only. Evaluate kernel sums with one augmented
    # support matrix per label. No readout, optimizer or menu code from the trial.
    observed=np.bincount(y,minlength=len(p))>0
    base=x@p.T
    offset=np.arange(len(p))*1e-10
    initial=(base-offset).argmax(axis=1)
    def pick(z):
        best=(z-offset).argmax(axis=1)
        return np.where(observed[best]&observed[initial],best,initial)
    def center(r,b,m):
        def kernel(a):
            return a*(1-r+r*a)
        out=np.empty_like(base)
        for j,row in enumerate(p):
            v=np.vstack((row,u[y==j]))
            w=np.ones(len(v))
            w[0]=b
            size=np.sqrt(w@kernel(v@v.T)@w)
            out[:,j]=(kernel(x@v.T)@w)/size
        return pick((1-m)*out+m*base)
    width,scale,epochs=config["bp"]
    require(width==0,"selected linear BP")
    z=np.c_[u*4,np.ones(len(u))]
    weights=np.zeros((z.shape[1],len(p)))
    m=v=0.
    for i in range(1,epochs+1):
        logits=z@weights+u@(scale*p).T
        un=np.exp(logits-logits.max(axis=1)[:,None])
        residual=un/un.sum(axis=1)[:,None]
        residual[np.arange(len(y)),y]-=1
        grad=z.T@residual/len(y)
        m=m*.9+grad*.1
        v=v*.999+grad**2*.001
        weights-=.02*(m/(1-.9**i))/((v/(1-.999**i))**.5+1e-8)
    bp=pick(x@(scale*p+4*weights[:-1].T).T+weights[-1])
    r,b,a=config["edit"]
    return dict(edit=center(r,b,a),fixed=center(0,1,0),linear=center(0,b,a),bp=bp,prior=initial)


def replay(case,truth,keep,actions,reported):
    require(reported["actions"]=={k:digest(v.tolist()) for k,v in actions.items()},"action mismatch")
    for arm,panel in reported["panels"].items():
        for selection,row in panel.items():
            selected={i for i,t in enumerate(truth) if (selection=="all" or keep[i])
                      and ((i%10<4)==(arm=="four") if case[0]=="A" else True)}
            cluster={i:i//10 if case[0]=="A" else int(truth[i]) for i in selected}
            right={k:{i for i in selected if v[i]==truth[i]} for k,v in actions.items()}
            require(row["n"]==len(selected) and row["active_clusters"]==len(set(cluster.values()))
                    and row["hits"]=={k:len(v) for k,v in right.items()},"panel")
            for k,d in row["effects"].items():
                win=right["edit"]-right[k]
                lose=right[k]-right["edit"]
                counter=Counter(cluster[i] for i in win)
                counter.subtract(cluster[i] for i in lose)
                w=sum(x>0 for x in counter.values())
                l=sum(x<0 for x in counter.values())
                tail=1-Fraction(sum(comb(w+l,i) for i in range(w)),2**(w+l))
                require(d==dict(wins=w,losses=l,ties=row["clusters"]-w-l,gain=len(win)-len(lose),
                    rescued=len(win),lost=len(lose),tail=str(tail),meets=140*tail<=1),"pair replay")


def run(folder,old,test,results):
    doc=checked(results,RESULT)
    meta=checked(test/"wide_hold.json",HOLD)
    for case,fit,_,_,origin in cases(folder,old):
        row=doc["cases"][case]
        k=case[0].lower()
        with np.load(test/(k+".npz"),allow_pickle=False) as f:
            z,y,keep=f["x"],f["y"],f["flags"]
        from wide_source import pin
        require(pin(z)==meta[k]["features"] and digest(y.tolist())==meta[k]["labels"]
                and digest(keep.tolist())==meta[k]["flags"],"input")
        x=z-origin
        x=x/np.sqrt((x*x).sum(1))[:,None]
        replay(case,y,keep,recover(*fit,x,row["params"]),row)
        print(case,len(x),"replayed",flush=True)


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
