"""Cut oracle for signed coordinate edits. Float LP/MILP propose only, proof data are integers."""
from collections import Counter
import json
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import Bounds,LinearConstraint,linprog,milp

from . import rank as eq
from . import signcheck as test
from . import pairs as cover

g,m,r,c,check=eq.g,eq.m,eq.r,eq.c,eq.check
ATTEMPTS=64
BUDGET=11


def labels(coeff):
    return tuple(j+85*int(x<0) for j,x in enumerate(coeff) if x)


def row(a,h,proof):
    check(proof and all(type(w) is int and w>0 and 0<=i<len(a) for i,w in proof))
    return [sum(w*int(a[i,j]) for i,w in proof) for j in range(a.shape[1])],sum(w*int(h[i]) for i,w in proof)


def violated(coeff,rhs,bases):
    return {j for j,base in enumerate(bases.tolist()) if sum(x*y for x,y in zip(base,coeff,strict=True))<rhs}


def decode(choice):
    check(len(choice)==len(set(j%85 for j in choice)) and all(0<=j<170 for j in choice))
    return np.array([j%85 for j in choice],np.int64),np.array([1 if j<85 else -1 for j in choice],np.int64)


def template(a):
    n=a.shape[1]
    count=len(a)
    return np.vstack([np.c_[a.T,-np.eye(n)],np.c_[-a.T,-np.eye(n)],
                      np.r_[np.zeros(count),np.ones(n)]])


def oracle(a,h,base,choice,pre):
    # Favor sparse aggregate rows by normalizing the one-norm of lambda^T A.
    ids,s=decode(choice)
    n=a.shape[1]
    sign=np.c_[s[:,None]*a[:,ids].T,np.zeros((len(ids),n))]
    mat=np.vstack([pre,sign])
    rhs=np.zeros(len(mat))
    rhs[len(pre)-1]=1
    gap=h-a@base
    result=linprog(np.r_[-gap,np.zeros(n)],A_ub=mat,b_ub=rhs,method="highs")
    if not result.success or result.fun>=-1e-8:
        return None
    factors=eq.integerize(result.x[:len(a)])
    proof=[[i,z] for i,z in enumerate(factors) if z]
    if not proof or any(v<=0 for _,v in proof):
        return None
    coeff,bound=row(a,h,proof)
    if set(labels(coeff))&set(choice) or 0 not in violated(coeff,bound,base[None]):
        return None
    return proof


def proposal(a,h,base,choice):
    ids,s=decode(choice)
    if not len(ids):
        return base.copy() if (a@base>=h).all() else None
    upper=g.CAP-s*base[ids]
    result=milp(np.ones(len(ids)),integrality=1,bounds=Bounds(0,upper),
        constraints=LinearConstraint(a[:,ids]*s,h-a@base,np.inf),options={"node_limit":128})
    if result.x is None:
        return None
    change=np.rint(result.x).astype(np.int64)
    w=base.copy()
    w[ids]+=s*change
    if (change<0).any() or abs(w).max()>g.CAP or not (a@w>=h).all():
        return None
    return w


def candidate(keys,budget):
    masks={sum(1<<j for j in key) for key in keys}
    reduced=[tuple(cover.coords(mask)) for mask in cover.compress(masks)]
    return test.branch(reduced,budget,True)


def search(a,h,models,initial,budget=BUDGET,limit=ATTEMPTS):
    pre=template(a)
    groups=[set() for _ in models]
    def distribute(tag,affected):
        check(tag)
        for j in affected:
            groups[j].add(tuple(tag))
    for key,ids in initial:
        distribute(key,ids)
    deficits=models@a.T<h
    for j,v in enumerate(a):
        if deficits[:,j].any():
            distribute(labels(v.tolist()),np.flatnonzero(deficits[:,j]))
    proofs=[]
    verdicts=[]
    for i,base in enumerate(models):
        nodes=0
        before=len(proofs)
        witness=None
        for k in range(limit+1):
            answer,n=candidate(groups[i],budget)
            nodes+=n
            if answer is None:
                status="excluded"
                break
            if k==limit:
                status="limit"
                break
            proof=oracle(a,h,base,answer,pre)
            if proof is None:
                head=proposal(a,h,base,answer)
                status="head" if head is not None else "unknown"
                if head is not None:
                    witness=[[int(j),int(head[j])] for j in np.flatnonzero(head!=base)]
                break
            coeff,rhs=row(a,h,proof)
            key=labels(coeff)
            check(key not in groups[i])
            distribute(key,violated(coeff,rhs,models))
            check(key in groups[i])
            proofs.append(proof)
        verdicts.append([status,witness,before,len(proofs),nodes])
    return proofs,verdicts



def run(repo,reference):
    stamp=c.tick()
    q=r.inputs(reference)
    models,count=np.unique(q,axis=0,return_counts=True)
    cases=g.source.b.groups(repo)
    raw=(g.HERE/"signed.json").read_bytes()
    initial=json.loads(raw)
    times=dict(prepare=c.time_since(stamp))
    reports={}
    for mode in m.MODES:
        now=c.tick()
        a,h,_=g.table(r.keys_for(cases,mode),r.direction(mode))
        known=test.sign_rows(initial[mode]["proofs"],a,h,models)
        proofs,verdicts=search(a,h,models,known)
        sums=Counter()
        for n,item in zip(count,verdicts,strict=True):
            sums[item[0]]+=int(n)
        reports[mode]=dict(cuts=proofs,verdicts=verdicts,times=dict(sums))
        times[mode]=c.time_since(now)
    times["total"]=c.time_since(stamp)
    return dict(budget=BUDGET,limit=ATTEMPTS,input=g.sha256(raw).hexdigest(),results=reports),times


if __name__=="__main__":
    check(len(sys.argv)==4)
    m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
