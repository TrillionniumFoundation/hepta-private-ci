"""Shared-covariance unit readout from additive public cell statistics."""
from dataclasses import dataclass
from pathlib import Path
import sys
from itertools import product

import numpy as np

from contrast_edit import SOURCE
from massive_data import checked
from massive_panel import body,digest,require
from menu_direct import decision,winner
from wide_choose import cases,transfer
from wide_edit import unit,validate
from wide_source import pin

REG=(.25,1.,4.,16.,64.,256.)
BETA=(.25,.5,1.,2.)
MODE=("all","within")


@dataclass(frozen=True)
class Scatter:
    gram:np.ndarray
    total:np.ndarray
    counts:np.ndarray
    names:str

    def combine(self,other,sign=1):
        require(self.names==other.names and type(sign) is int and sign in (-1,1),
                "shared coordinate system")
        c=self.counts+sign*other.counts
        require(np.min(c)>=0,"negative count")
        return Scatter(self.gram+sign*other.gram,self.total+sign*other.total,c,self.names)

    def matrix(self,mode):
        require(mode in MODE,"mode")
        if mode=="all":
            return self.gram
        # Apply the correction only after merging: the same class may occur
        # on multiple cells with different empirical means.
        return self.gram-self.total.T@(self.total/np.maximum(1,self.counts)[:,None])


def collect(u,y,p):
    validate(u,y,p)
    return Scatter(u.T@u,np.eye(len(p))[y].T@u,np.bincount(y,minlength=len(p)),pin(p))


@dataclass(frozen=True)
class Pooled:
    names:np.ndarray
    count:np.ndarray
    weight:np.ndarray

    def act(self,x):
        return decision(x@self.names.T,x@self.weight.T,self.count,None)[0]


def serve(s,p,params):
    mode,reg,beta=params
    require(reg in REG and beta in BETA and pin(p)==s.names,"grid or basis")
    g=s.matrix(mode)
    direction=np.linalg.solve(g+reg*np.eye(len(g)),(s.total+beta*p).T).T
    return Pooled(p,s.counts,unit(direction))


def fit(u,y,p,params):
    return serve(collect(u,y,p),p,params)


def choose(u,y,p,x,truth):
    prior=x@p.T
    a=winner(prior)
    s=collect(u,y,p)
    rows=[]
    for mode,reg in product(MODE,REG):
        g=s.matrix(mode)
        both=np.linalg.solve(g+reg*np.eye(len(g)),np.vstack((s.total,p)).T)
        d,e=np.split(both,2,axis=1)
        for beta in BETA:
            z=unit((d+beta*e).T)
            pred=decision(prior,x@z.T,s.counts,None)[0]
            rows.append(dict(params=[mode,reg,beta],hits=int((pred==truth).sum()),
                lost=int(((pred!=truth)&(a==truth)).sum()),changes=int((pred!=a).sum())))
    require(len(rows)==48,"budget")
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
        out[k]=dict(size=table["size"],grids={"pooled":rows})
        top=min(rows,key=lambda z:(-z["hits"],z["lost"],z["changes"],z["params"]))
        p=fit(*data,top["params"]).act(x)
        require(int((p==y).sum())==top["hits"],"refit")
        best[k]=dict(**top,actions=digest(p.tolist()),grid=rows)
    selected=transfer(out["A3"],out["B3"],"pooled")
    return dict(input=SOURCE,selected=selected,development=best)


if __name__=="__main__":
    sys.stdout.buffer.write(body(freeze(*map(Path,sys.argv[1:])))+b"\n")
