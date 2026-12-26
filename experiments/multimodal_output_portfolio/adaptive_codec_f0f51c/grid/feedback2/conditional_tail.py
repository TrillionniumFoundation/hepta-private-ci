"""Choose prefix-dependent activation probabilities using historical speaker risk.

The optimizer uses SciPy only to propose a probability vector and cut weights.
A posteriori upper bounds need no optimization software.
"""
from argparse import ArgumentParser
import hashlib
from itertools import product
import json
from pathlib import Path

import numpy as np


ROOT=Path(__file__).resolve().parent
PIN="47973ee1d4c35dec7bb640c223f09bbf43cdbc11847693c0718fd10ac00f36bd"
N=32768
SEED=815321
DEN=20
GROUPS=((0,1),(2,3),(4,))
TOL=1.e-10


def table(name,pin):
    raw=(ROOT/f"last_conditional_{name}_v1.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=pin:
        raise ValueError("input identity")
    return json.loads(raw)


def resample(seed=SEED):
    ids=np.random.default_rng(seed).integers(12,size=(N,12))
    return np.column_stack([(ids==j).sum(1) for j in range(12)])


class Curves:
    def __init__(self,data,m):
        n=m@np.array(data["counts"])
        total=m@np.array(data["requests"])
        B=n.sum(1)
        if np.any(B<=0) or np.any(total<B):
            raise ArithmeticError("demand")
        self.ratio=B/total/3
        self.parts=[]
        for k,idx in enumerate(GROUPS):
            s=m@np.array(data["original"][k])
            q=s/np.maximum(n,1)
            h=(s*(1-q)).sum(1)/B
            u=np.stack([m@np.array(data["change"][j]) for j in idx],axis=1)
            a=(u*(1-2*q[:,None,:])).sum(2)/B[:,None]
            C=np.einsum("ijk,ilk->ijl",u,u/np.maximum(n[:,None,:],1))/B[:,None,None]
            self.parts.append((list(idx),1-2*h,a,C))

    def value(self,x):
        if x.shape!=(5,) or not np.all((x>=0)&(x<=1)):
            raise ValueError("activation")
        v=np.zeros_like(self.ratio)
        g=np.zeros((len(v),5))
        for idx,h,a,C in self.parts:
            z=x[idx]
            cz=C@z
            step=(a-cz)@z
            v+=self.ratio*step*(h-step)
            g[:,idx]=(self.ratio*(h-2*step))[:,None]*(a-2*cz)
        return v,g

    def cut(self,x):
        v,g=self.value(x)
        # Exact mass N/20 using a partial final observation. Resolve ties by index.
        j,r=divmod(N,DEN)
        ids=np.argsort(v,kind="stable")[:j+1]
        weights=np.full(len(ids),DEN/N)
        weights[-1]=r/N
        y=float(weights@v[ids])
        grad=weights@g[ids]
        return y,np.r_[y-grad@x,grad]


def train():
    from scipy.optimize import linprog
    data=table("calibration",PIN)
    curve=Curves(data,resample())
    # Enumerate all pure rules first. Ties prefer fewer attempts, then lexicographic order.
    records=[]
    for y in product((0,1),repeat=5):
        x=np.array(y,float)
        values,_=curve.value(x)
        paid=sum(p["paid"]*t for p,t in zip(data["detail"],y))
        records.append(dict(x=list(y),q05=float(np.quantile(values,.05)),tail=curve.cut(x)[0],paid=paid))
    best=min(records,key=lambda u:(-u["q05"],u["paid"],u["x"]))
    cuts=[]
    points=[]
    scores=[]
    x=np.array(best["x"],float)
    for step in range(160):
        y,c=curve.cut(x)
        points.append(x.tolist())
        scores.append(y)
        cuts.append(c*1.e6)
        A=np.array(cuts)
        lp=linprog([0]*5+[-1],A_ub=np.c_[-A[:,1:],np.ones(len(A))],b_ub=A[:,0],
                   bounds=[(0,1)]*5+[(None,None)],method="highs")
        if not lp.success:
            raise ArithmeticError(lp.message)
        # Each cut is global, so any convex combination supplies a valid upper bound.
        w=np.maximum(0,-lp.ineqlin.marginals)
        w/=w.sum()
        b=w@A
        upper=(b[0]+np.maximum(0,b[1:]).sum())/1.e6
        if upper<max(scores)-1.e-13:
            raise ArithmeticError("dual inconsistency")
        if upper-max(scores)<=TOL:
            break
        x=np.clip(lp.x[:5],0,1)
    else:
        raise ArithmeticError("no certificate")
    return dict(calibration=PIN,seed=SEED,draws=N,denominator=DEN,
                best_q=best,tail_x=points[int(np.argmax(scores))],tail=max(scores),upper=float(upper),
                steps=points,weights=w.tolist(),vertices=records)


def verify(recipe):
    curve=Curves(table("calibration",PIN),resample())
    if (recipe["calibration"],recipe["seed"],recipe["draws"],recipe["denominator"])!=(PIN,SEED,N,DEN):
        raise ValueError("recipe identity")
    w=np.array(recipe["weights"])
    points=np.array(recipe["steps"])
    if len(w)!=len(points) or not np.all(w>=0) or abs(w.sum()-1)>1.e-12:
        raise ValueError("cut weights")
    b=(w/w.sum())@np.stack([curve.cut(x)[1] for x in points])
    bound=b[0]+np.maximum(0,b[1:]).sum()
    y=curve.cut(np.array(recipe["tail_x"]))[0]
    if max(abs(y-recipe["tail"]),abs(bound-recipe["upper"]))>1.e-13 or not -1.e-13<=bound-y<=TOL+1.e-13:
        raise ArithmeticError("tail interval")
    return dict(lower=y,upper=float(bound))


if __name__=="__main__":
    p=ArgumentParser()
    p.add_argument("--check",action="store_true")
    if p.parse_args().check:
        ans=verify(json.loads((ROOT/"conditional_fit_v1.json").read_text()))
    else:
        ans=train()
        verify(ans)
    print(json.dumps(ans,sort_keys=True,indent=2,allow_nan=False))
