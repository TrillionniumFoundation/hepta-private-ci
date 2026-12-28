"""Contrast targets and a sufficient-statistic solution for a frozen feature map."""
from dataclasses import dataclass
from pathlib import Path
import sys

import numpy as np
from massive_data import checked
from massive_panel import body,digest,require
from menu_direct import decision,winner
from wide_choose import cases,transfer
from wide_edit import validate

SOURCE="25eb2b326fc819266fb8610d03175d17506e23669ac76f74cec4b317a406cd2c"
REG=(1/32,1/8,1/2,2.,8.,32.)
WEIGHT=(0.,1/16,1/4,1.)
TEMP=(0,16)


def targets(u,y,p,temp):
    require(temp in TEMP,"temperature")
    logits=temp*(u@p.T)
    other=np.exp(logits-logits.max(axis=1,keepdims=True))
    other/=other.sum(axis=1,keepdims=True)
    return np.eye(len(p))[y]-other


@dataclass(frozen=True)
class Moments:
    gram:np.ndarray
    cross:np.ndarray
    count:np.ndarray
    origin:str
    temp:int

    def combine(self,b,sign=1):
        require((self.origin,self.temp)==(b.origin,b.temp) and
                type(sign) is int and sign in (1,-1),"feature or sign mismatch")
        c=self.count+sign*b.count
        require((c>=0).all(),"negative mass")
        return Moments(self.gram+sign*b.gram,self.cross+sign*b.cross,c,self.origin,self.temp)

    def directions(self,reg):
        require(reg in REG,"regularization")
        gram=self.gram+np.eye(len(self.gram))*reg
        m=np.linalg.solve(gram,self.cross)
        require(np.isfinite(m).all(),"solve")
        return (1+reg)*m.T


def moments(u,y,p,t):
    from wide_source import pin
    validate(u,y,p)
    v=targets(u,y,p,t)
    return Moments(u.T@u,u.T@v,np.bincount(y,minlength=len(p)),pin(p),t)


@dataclass(frozen=True)
class Model:
    p:np.ndarray
    count:np.ndarray
    w:np.ndarray

    def act(self,x):
        return decision(x@self.p.T,x@self.w.T,self.count,None)[0]


def fit(u,y,p,params):
    t,reg,alpha=params
    require(alpha in WEIGHT,"prior")
    z=moments(u,y,p,t)
    return Model(p,z.count,z.directions(reg)+alpha*p)


def choose(u,y,p,x,truth):
    prior=x@p.T
    a=winner(prior)
    rows=[]
    for t in TEMP:
        sums=moments(u,y,p,t)
        for reg in REG:
            edit=x@sums.directions(reg).T
            for alpha in WEIGHT:
                pred=decision(prior,edit+alpha*prior,sums.count,None)[0]
                rows.append(dict(params=[t,reg,alpha],hits=int((pred==truth).sum()),
                    lost=int(((pred!=truth)&(a==truth)).sum()),changes=int((pred!=a).sum())))
    require(len(rows)==48,"search budget")
    return rows


def freeze(folder,old,choices):
    source=checked(choices,SOURCE)
    out={}
    best={}
    for k,data,x,y,_ in cases(folder,old):
        if k not in ("A3","B3"):
            continue
        table=source["choices"][k]
        rows=choose(*data,x,y)
        out[k]=dict(size=table["size"],grids={"contrast":rows,**table["grids"]})
        top=min(rows,key=lambda z:(-z["hits"],z["lost"],z["changes"],z["params"]))
        p=fit(*data,top["params"]).act(x)
        require(int((p==y).sum())==top["hits"],"refit")
        best[k]=dict(**top,actions=digest(p.tolist()),grid=rows)
    selected={key:transfer(out["A3"],out["B3"],key) for key in ("contrast","bp","edit")}
    require(all(selected[k]==v for k,v in source["C10"].items()),"baseline")
    return dict(input=SOURCE,selected=selected,development=best)


if __name__=="__main__":
    sys.stdout.buffer.write(body(freeze(*map(Path,sys.argv[1:])))+b"\n")
