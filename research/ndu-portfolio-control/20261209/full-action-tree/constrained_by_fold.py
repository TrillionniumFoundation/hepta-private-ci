"""Solve a convex lower relaxation and realize its finite-history behavior probabilities."""
import itertools
import json
from fractions import Fraction as F
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

from tree_model import TreeModel,canonical,read


class Relaxation:
    def __init__(self,model,price):
        self.m=model
        self.nwords=len(model.words)
        self.shape=(model.N,self.nwords)
        self.stop=np.zeros(self.shape)
        self.loss=np.zeros(self.shape)
        self.leaves={}
        for h,group in model.cells.items():
            word=tuple(a for a,b in h)
            i=model.index[word]
            idx=np.array(group)*self.nwords+i
            self.leaves[h]=idx
            for j in group:
                cost=model.records[j][i]["cost"]
                self.stop[j,i]=float(1/(1+model.kt[j][i]+price*F(190-cost,190)))
        bounds={}
        self.chords={}
        for h in model.depths:
            terminal=float(self.stop.ravel()[self.leaves[h]].mean())
            lower=[terminal]
            upper=[terminal]
            if len(h)<3:
                for a in model.actions:
                    edges=model.edges[h,a]
                    lo=sum(float(p)*bounds[k][0] for k,p in edges)
                    hi=sum(float(p)*bounds[k][1] for k,p in edges)
                    s=1/((1+lo/16)*(1+hi/16))
                    t=lo*hi*s/16
                    self.chords[h,a]=(s,t)
                    lower.append(lo/(1+lo/16))
                    upper.append(hi/(1+hi/16))
            bounds[h]=(min(lower),max(upper))
        chain={(): (1.,0.)}
        for h in reversed(model.depths):
            d,c=chain[h]
            idx=self.leaves[h]
            self.loss.ravel()[idx]=c+d*self.stop.ravel()[idx]
            if len(h)<3:
                for a in model.actions:
                    s,t=self.chords[h,a]
                    for k,p in model.edges[h,a]:
                        chain[k]=(d*s,c+d*t)
        rows={}
        for k in model.observations[0]:
            rows[k]=np.concatenate([v[k] for v in model.observations],axis=0)
        labels=rows["text"]
        D=(labels[:,None,:]!=labels[None,:,:]).sum(axis=2).astype(float)
        for k,scale in (("image",255),("audio",32767),("video",255)):
            A=rows[k].reshape(len(D),-1).astype(float)
            dot=A@A.T
            norms=np.diag(dot)
            D+=(norms[:,None]+norms[None,:]-2*dot)/(A.shape[1]*scale**2)
        self.K=sum(np.exp(-D/(2*s*s)) for s in (.1,.3,1.))/3
        self.target=np.array(model.kt,dtype=float).ravel()
        self.ids=[]
        self.columns=[]
        self.means=[]
        self.linear=[]
        self.mt=[]
        self.keys={}
        self.gram=np.zeros((0,0))

    def lmo(self,score):
        v={}
        choice={}
        for h in self.m.depths:
            best=(float(score[self.leaves[h]].mean()),0,"stop")
            if len(h)<3:
                for i,a in enumerate(self.m.actions,1):
                    value=sum(float(p)*v[ch] for ch,p in self.m.edges[h,a])
                    best=min(best,(value,i,a))
            v[h],_,choice[h]=best
        ids=self.m.realize({canonical(h):a for h,a in choice.items()})[0]
        return v[()],ids

    def register(self,ids):
        key=tuple(ids)
        if key in self.keys:
            return self.keys[key],False
        col=np.arange(self.m.N)*self.nwords+np.array(ids)
        mean=self.K[:,col].mean(axis=1)
        q=np.array([mean[old].mean() for old in self.columns])
        n=len(q)
        Q=np.empty((n+1,n+1))
        Q[:n,:n]=self.gram
        Q[-1,:n]=Q[:n,-1]=q
        Q[-1,-1]=mean[col].mean()
        self.gram=Q
        self.keys[key]=n
        self.ids.append(key)
        self.columns.append(col)
        self.means.append(mean)
        self.linear.append(float(self.loss.ravel()[col].mean()))
        self.mt.append(float(self.target[col].mean()))
        return n,True

    def risk(self,w):
        return float(1-2*w@self.mt+w@self.gram@w)

    def optimize(self,initial,rho=None):
        initial=np.pad(initial,(0,len(self.ids)-len(initial)))
        Q=self.gram
        mt=np.asarray(self.mt)
        linear=np.asarray(self.linear)
        n=len(mt)
        def rr(w):return 1-2*w@mt+w@Q@w
        def gr(w):return 2*(Q@w-mt)
        con=[dict(type="eq",fun=lambda w:w.sum()-1,jac=lambda w:np.ones(n))]
        if rho is None:
            obj=lambda w:(rr(w),gr(w))
        else:
            obj=lambda w:(w@linear,linear)
            con.append(dict(type="ineq",fun=lambda w:rho-rr(w),jac=lambda w:-gr(w)))
        out=minimize(obj,initial,jac=True,bounds=[(0,1)]*n,constraints=con,method="SLSQP",
                     options={"ftol":2e-13,"maxiter":300})
        w=np.maximum(out.x,0)
        w/=w.sum()
        if rho is not None and (not hasattr(out,"multipliers") or len(out.multipliers)<2):
            raise ValueError(out.message)
        return w,(max(0.,float(out.multipliers[-1])) if rho is not None else 1.)

    def search(self,initial,rho=None,limit=70):
        w=initial
        trace=[]
        for epoch in range(limit):
            w,eta=self.optimize(w,rho)
            mu=sum(weight*self.means[k] for k,weight in enumerate(w) if weight>0)
            witness=2*eta*(mu-self.target)
            score=witness if rho is None else witness+self.loss.ravel()
            v,ids=self.lmo(score)
            point=self.risk(w) if rho is None else w@self.linear
            grad_own=sum(weight*score[self.columns[k]].mean() for k,weight in enumerate(w) if weight>0)
            lower=point+v-grad_own+(0 if rho is None else eta*(self.risk(w)-rho))
            trace.append(dict(iteration=epoch,primal=float(point),lower=float(lower),risk=self.risk(w),eta=eta))
            if point-lower<2e-8:
                break
            _,new=self.register(ids)
            if not new:
                break
        return w,trace

    def strategy(self,weights):
        # Reconstruct the behavior policy by conditioning the common mixture on
        # the visible action history. Every seed in a cell must imply the same row.
        D=2**48
        weights=np.pad(weights,(0,len(self.ids)-len(weights)))
        units=np.floor(D*weights).astype(np.int64)
        for i in np.argsort(-(D*weights-units))[:D-int(units.sum())]:units[i]+=1
        assert units.sum()==D
        active=[(k,int(n)) for k,n in enumerate(units) if n]
        policy={}
        for h,group in self.m.cells.items():
            word=tuple(a for a,b in h)
            mass={a:0 for a in ("stop",*self.m.actions)}
            for k,n in active:
                choices=set()
                for j in group:
                    chosen=self.m.words[self.ids[k][j]]
                    choices.add(None if chosen[:len(h)]!=word else ("stop" if len(h)==len(chosen) else chosen[len(h)]))
                assert len(choices)==1
                action=choices.pop()
                if action is not None:mass[action]+=n
            total=sum(mass.values())
            if not total:
                policy[h]={"stop":D}
                continue
            div={a:divmod(n*D,total) for a,n in mass.items()}
            row={a:q for a,(q,r) in div.items()}
            for a in sorted(mass,key=lambda a:(-div[a][1],a))[:D-sum(row.values())]:row[a]+=1
            policy[h]={a:q for a,q in row.items() if q}
            assert sum(policy[h].values())==D
        return policy,active


def evaluate_behavior(rel,policy):
    m=rel.m
    D=2**48
    v={}
    sequence={():1.}
    incidence=np.zeros(rel.shape)
    for h in reversed(m.depths):
        row=policy.get(h,{"stop":D})
        reach=sequence.get(h,0.)
        incidence.ravel()[rel.leaves[h]]=reach*row.get("stop",0)/(m.N*D)
        for a,n in row.items():
            if a!="stop":
                for child,p in m.edges[h,a]:
                    sequence[child]=reach*n/D
    mass=incidence.ravel()
    assert abs(mass.sum()-1)<1e-12
    for h in m.depths:
        row=policy.get(h,{"stop":D})
        w=(row.get("stop",0)/D)*rel.stop.ravel()[rel.leaves[h]].mean()
        for a,n in row.items():
            if a!="stop":
                z=sum(float(p)*v[child] for child,p in m.edges[h,a])
                w+=(n/D)*z/(1+z/16)
        v[h]=w
    positive=np.flatnonzero(mass)
    w=mass[positive]
    kernel=rel.K[np.ix_(positive,positive)]
    r=1-2*w@rel.target[positive]+w@kernel@w
    return dict(W=float(v[()]),U=float(1/v[()]),R=float(r),active_terminals=len(w),
                mean_credits=sum(mass[j*rel.nwords+i]*m.records[j][i]["cost"] for j,i in zip(*np.nonzero(incidence))))


def run(root,out,fold="fit"):
    if fold not in {"fit","test"}:
        raise ValueError(fold)
    assert not out.exists()
    out.mkdir()
    m=TreeModel(root,fold)
    rel=Relaxation(m,F(1,4))
    # Seed with all 156 schedules before generating adaptive columns. Retain
    # only the best linear, best static-risk, and unconstrained Bellman seeds
    # initially to keep the small master well conditioned.
    pure=[(i,)*m.N for i in range(rel.nwords)]
    risk=lambda ids:1-2*rel.target[np.arange(m.N)*rel.nwords+np.array(ids)].mean()+rel.K[np.ix_(np.arange(m.N)*rel.nwords+np.array(ids),np.arange(m.N)*rel.nwords+np.array(ids))].mean()
    rel.register(min(pure,key=risk))
    rel.register(rel.lmo(rel.loss.ravel())[1])
    row=np.array([1.]+[0.]*(len(rel.ids)-1))
    minw,rtrace=rel.search(row,limit=100)
    rmin=rel.risk(np.pad(minw,(0,len(rel.ids)-len(minw))))
    report={"status":"posthoc full-history constrained solve","fold":fold,"risk_search_trace":rtrace,"caps":{}}
    for rho in (.5,.6,.65,.7,.75,1.0):
        if rmin>rho-1e-10:
            report["caps"][str(rho)]={"status":"no certified primal here","candidate_min_R":rmin,
                "numeric_min_R_lower":max(r["lower"] for r in rtrace)}
            continue
        w,trace=rel.search(minw,rho-1e-9,limit=100)
        pol,columns=rel.strategy(w)
        val=evaluate_behavior(rel,pol)
        eta=trace[-1]["eta"]
        lo=max(s["lower"]-s["eta"]*1e-9 for s in trace)
        assert val["R"]<=rho
        encoded={canonical(h):r for h,r in pol.items()}
        file=out/f"POLICY-{round(rho*100):03d}.json"
        file.write_text(json.dumps(encoded,sort_keys=True)+"\n")
        report["caps"][str(rho)]={"status":"feasible in double evaluation; independent bound pending","primal":val,
            "numeric_inverse_lower":lo,"numeric_inverse_gap":val["W"]-lo,"eta":eta,"trace":trace,
            "policy_file":file.name,"columns":[{"units":n,"terminal_indices":rel.ids[k]} for k,n in columns]}
        print(rho,val["U"],val["R"],val["W"]-lo,len(columns),flush=True)
    report["column_count"]=len(rel.ids)
    (out/"RESULT.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    import sys
    run(Path(sys.argv[1]),Path(sys.argv[2]),*sys.argv[3:])
