"""Reconstruct symbolic outputs for fixed paired comparisons. No online service."""
from dataclasses import dataclass
from pathlib import Path
import json
import sys
from collections import Counter
from hashlib import sha256
from fractions import Fraction

HERE = Path(__file__).resolve().parent
ORGANIC = HERE.parent / "organic"
sys.dont_write_bytecode = True
sys.path.insert(0,str(ORGANIC))
import data as old
import numpy as np

N = old.N
assert N==15607
PAIRS = [
    ("gate_uncertain", "single"),
    ("gate_union", "single"),
    ("viable1.0", "equal"),
    ("gate_uncertain", "pooled"),
    ("gate_uncertain", "gate_union"),
    ("gate_uncertain", "idle"),
    ("tree", "single"),
    ("extension1", "viable1.0"),
    ("gate_initial", "single"),
    ("rewire1", "drop1"),
]
PRICES = (0, 1)


@dataclass
class Policy:
    name: str
    outputs: list
    edges: int

    def audit(self):
        return dict(hit=sum(y==p for y,p in zip(old.gold,self.outputs,strict=True)),
                    false=sum(not y and bool(p) for y,p in zip(old.gold,self.outputs,strict=True)),
                    calls=sum(map(len,self.outputs)), edges=self.edges)


def paths(name):
    if name=="idle":
        return Policy(name,[[]]*N,0)
    tails = {}
    if name.startswith("gate_"):
        m=np.load(ORGANIC/"gate.npz")[name[5:]]
        edges=int(m[:,4].sum())
    elif name=="viable1.0":
        m=np.load(ORGANIC/"corrected.npz")["1.0"]
        edges=3*N
    elif name=="extension1":
        m=np.load(ORGANIC/"terminal.npz")[name]
        edges=3*N
        logs=json.loads((ORGANIC/"terminal.json").read_text())
        tails={r:(typ,pos) for fold in logs for r,_,_,typ,pos in fold["chosen"][1]}
    else:
        m=np.load(ORGANIC/"routes.npz")[name]
        edges=N if name=="pooled" else sum(int(a).bit_count() for a in m[:,4])
    path=[]
    for domain,_,_,_,_,b,n,_ in old.ep:
        dom="O" if domain=="retail" else "R"
        state={}
        for r in range(b,b+n):
            pred=old.interp(old.grammar[m[r,3]],old.obs[r],dom,state)
            if r in tails:
                typ,pos=tails[r]
                extra=old.interp(("p","h","c","L")[typ],old.obs[r],dom,state.copy())
                pred += [extra[:1],extra,extra[-1:],extra[1:2],extra[1:],extra[::-1]][pos]
            assert len(path)==r and len(pred)==m[r,2]
            assert (pred==old.gold[r])==bool(m[r,0]) and bool(pred)==bool(m[r,1])
            path.append(pred)
    ans=Policy(name,path,edges)
    saved=json.loads((ORGANIC/"summary.json").read_text())["summary"][name]
    assert len(path)==N and all(saved[k]==v for k,v in ans.audit().items())
    return ans


def records():
    return {k:paths(k) for k in sorted({x for p in PAIRS for x in p})}


def tools(p):
    return tuple(op for op,arg in p)


def bounds(a,b,h,level,metadata=None):
    """a,b are candidate predictions. Reference metadata may be arity or ordered names."""
    if level=="naive":
        return -1-h,1+h
    if a==b:
        return 0,0
    if level=="outputs":
        return -1-h*int(not b),1+h*int(not a)
    if not metadata:
        value=(1+h)*(int(not a)-int(not b))
        return value,value
    key=len if level=="length" else tools
    return -int(key(b)==metadata),int(key(a)==metadata)


def contrast(a,b):
    x,y=a.audit(),b.audit()
    d={k:x[k]-v for k,v in y.items()}
    d["fixed_cost_64"]=4*d["calls"]+d["edges"]
    d["hit_less_fixed_cost_64"]=64*d["hit"]-d["fixed_cost_64"]
    d["break_even_h"]=(str(Fraction(d["hit_less_fixed_cost_64"],64*d["false"]))
                       if d["false"] else None)
    return d


def population(a,b,h,level):
    """Row utility differences before known expenses, exact integer units."""
    rows=[]
    for p,q,y in zip(a.outputs,b.outputs,old.gold,strict=True):
        meta=len(y) if level=="length" else tools(y) if level=="names" else None
        lo,hi=bounds(p,q,h,level,meta)
        x=int(p==y)-int(q==y)-h*(not y)*(int(bool(p))-int(bool(q)))
        assert lo<=x<=hi and type(x) is int
        rows.append((lo,hi,x))
    diff=contrast(a,b)
    assert sum(x for _,_,x in rows)==diff["hit"]-h*diff["false"]
    return rows


def inputs():
    names=["data.py","projection.json","features.json","obs.json.gz","gold.json.gz",
           "split.json.gz","routes.npz","gate.npz","corrected.npz","terminal.npz",
           "terminal.json","summary.json"]+[f"acct{i}.npz" for i in range(5)]
    return {f:sha256((ORGANIC/f).read_bytes()).hexdigest() for f in names}


if __name__=="__main__":
    z=records()
    for a,b in PAIRS:
        x,y=z[a],z[b]
        print(a,b, contrast(x,y))
        for level in ("outputs","length","names"):
            rows=population(x,y,1,level)
            print(" ",level,sum(l!=u for l,u,_ in rows),
                  dict(Counter(u-l for l,u,_ in rows if l!=u)),
                  sum(l for l,u,_ in rows),sum(u for l,u,_ in rows))
