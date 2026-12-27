"""Exact dyadic enclosures for stored input and coefficient arrays, no test values exported."""
from fractions import Fraction as Q
from math import isqrt
from pathlib import Path
import json
import sys

import numpy as np
from scipy.linalg import hadamard
from distributed.fit import N,LAMBDA
from entropy.study import features
from flow.paired import load

ROOT=Path(__file__).resolve().parent
LEVELS=2**32-1
RATE=2**27
ERR=Q(32,2*RATE)
NOISE=Q("1e-13")


def rounded(a):
    assert a.shape[1]==N==1024 and np.max(abs(a))<=8.
    q=np.rint(a*RATE).astype(np.int64)
    # Per-coordinate squares fit int64. Object reduction uses Python integers.
    assert np.max(abs(q))<=8*RATE
    ss=max((q*q).sum(axis=1,dtype=object))
    return q,isqrt(int(ss))+1


def proof(summary):
    x,w=summary["x_units"],summary["w_units"]
    assert x*w*2<2**63
    scale=Q(*summary["scale_ratio"])
    margin=Q(summary["grid_margin"],RATE**2)-2*((x+w)*ERR/RATE+ERR**2)
    # Additional worst-case command error allowed at EACH station.
    extra=Q("1e-11")
    quote=Q(4,25*LEVELS)+12*NOISE
    budget=N*(quote+extra)/scale
    upper=scale*(Q(x,RATE)+ERR)*(Q(w,RATE)+ERR)+N*(quote+extra)
    assert upper<Q(".02")
    assert margin>2*budget
    return dict(margin_lower=float(margin),score_upper=float(budget),
                drive_upper=float(upper),remaining_gap=float(margin-2*budget))


def witness(data,name):
    x,y,_,n,t=load(data,name,13)
    f=features(x,n,name)
    a=f[:n]
    h=hadamard(N,dtype=float)[:a.shape[1]]/32
    w=h.T@np.linalg.solve(a.T@a/n+LAMBDA*np.eye(len(h)),a.T@y[:n]/n)
    scale=.017/np.sqrt(1.+25.*np.linalg.norm(w,axis=0).max()**2)
    z=f[t:]@h
    p,u=rounded(z)
    q,v=rounded(w.T)
    assert 2*u*v<2**63
    scores=p@q.T
    assert np.all(scores.argmax(1)==(z@w).argmax(1))
    order=np.sort(scores,axis=1)
    record=dict(task=name,rows=len(z),x_units=u,w_units=v,
                scale_ratio=list(float(scale).as_integer_ratio()),
                grid_margin=int(np.min(order[:,-1]-order[:,-2])))
    record.update(proof(record))
    return record


if __name__=="__main__":
    assert __debug__
    path=ROOT/"margin.json"
    if len(sys.argv)>1:
        generated=[witness(sys.argv[1],name) for name in ("av","har","digits")]
        if "--write" in sys.argv:
            path.write_text(json.dumps(generated,indent=2)+"\n")
    old=json.loads(path.read_text())
    assert len(old)==3 and sum(row["rows"] for row in old)==3847
    for row in old:
        for key,z in proof(row).items():
            assert row[key]==z
    if len(sys.argv)>1:
        for row,new in zip(old,generated,strict=True):
            assert all(row[k]==new[k] for k in ("task","rows","x_units","w_units","grid_margin"))
            assert abs(row["score_upper"]-new["score_upper"])<1.e-12
    print(old)
