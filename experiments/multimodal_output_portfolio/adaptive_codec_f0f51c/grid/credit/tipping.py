"""Minimum number of newly filled recordings in a worst-case completion experiment."""

import argparse
import math
import os
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

import holdout as h
import missing_words as mw
import omission
import outcome_table
import paired_loss


def precompute(counts,x,y,items):
    table=np.zeros((4,len(items),2))
    for b in range(4):
        for u,v in zip(x,y,strict=True):
            point,gap,_=mw.upper(counts[b],u[b],v[b],items,math.exp((b//2)/32))
            table[b,:,0]+=point
            table[b,:,1]+=point+gap
    return table


def best(counts,table,grid,lookup):
    # Optimize the two prompt splits separately at each common signal histogram.
    curves=np.stack([table[2*j,lookup[:,0]]+table[2*j+1,lookup[:,1]] for j in (0,1)])
    by_signal=np.maximum.reduceat(curves,grid.begin,axis=1).sum(0)
    rank=int(by_signal[:,0].argmax())
    lo=grid.begin[rank]
    hi=grid.begin[rank+1] if rank+1<len(grid.begin) else len(grid.cells)
    picks=lo+curves[:,lo:hi,0].argmax(1)
    allocation=grid.cells[picks].reshape(4,4)
    if (
        not np.array_equal(allocation[:2].sum(0),allocation[2:].sum(0))
        or allocation.sum()!=2*grid.extra
    ):
        raise ArithmeticError("joined cells")
    body=by_signal.max(0)/(3*(counts.sum()+2*grid.extra))
    if not 0<=body[1]-body[0]<1e-10:
        raise ArithmeticError("support slack")
    return body,allocation


def independently(counts,x,y,add):
    # Different coordinates. Search equal media q directly, score the two
    # policies separately, and then recover the original nested population risk.
    costs=np.broadcast_to(np.array([0.,0.,1.,1.])[:,None]/128,(4,4))
    keep=np.flatnonzero(add)
    denom=(counts+add).ravel().astype(float)
    def calc(quality,u,v):
        q=np.zeros(16,dtype=quality.dtype)
        q[keep]=quality
        t=q.reshape(4,4)
        net0=3*t/8-costs
        net1=(1+3*t)/8+t/2-costs
        values=[M-add*np.expm1(-4*n)/4 for M,n in ((u,net1),(v,net0))]
        return outcome_table.risk(denom,values[0].ravel())-outcome_table.risk(denom,values[1].ravel())
    scores=[]
    for u,v in zip(x,y,strict=True):
        def loss(q):
            return -4096*calc(q,u,v)
        sol=minimize(loss,np.full(len(keep),.12),method="SLSQP",bounds=[(0,1)]*len(keep),
                     options={"ftol":1e-12,"maxiter":500},jac="cs")
        if not np.isfinite(sol.fun) or not sol.success:
            raise ArithmeticError(("witness optimization",sol.status,sol.message))
        scores.append(-float(sol.fun)/4096)
    return sum(scores)/3


def run(out,token):
    if h.rg.sha(out/"missing.json")!=token:
        raise ValueError("earlier bound")
    prior=h.read(out/"missing.json")
    if prior["code"]["missing_words.py"]!=h.rg.sha(Path(mw.__file__)):
        raise ValueError("different solver")
    ledger=h.bundle(out/"paired.npz",prior["paired"])
    counts=ledger["actor_count"].sum(0).reshape(4,4)
    extra=prior["missing"]
    mw.concavity(counts,extra)
    layout=omission.layout(extra)
    items,_=paired_loss.compress(layout)
    stride=(extra+1)**np.arange(4)
    order=np.argsort(items@stride)
    def mass(label):
        return ledger["market_"+label+"_actor_mass"].sum(1).reshape(3,4,4)
    x=mass("B")
    tables={k:precompute(counts,x,mass(k),items) for k in ("W","S")}
    reports={k:[] for k in tables}
    for m in range(extra+1):
        grid=omission.layout(m)
        ix=order[np.searchsorted(items[order]@stride,grid.cells@stride)]
        if not np.array_equal(items[ix],grid.cells):
            raise ArithmeticError("count indexing")
        for k,tab in tables.items():
            value,add=best(counts,tab,grid,ix)
            row=dict(extras=m,lower=-float(value[1]),feasible=-float(value[0]))
            if m:
                check=-independently(counts,x,mass(k),add)
                if abs(row["feasible"]-check)>1.e-10:
                    raise ArithmeticError(("witness",m,k,check,row))
                row["direct"]=check
            reports[k].append(row)
    for k,series in reports.items():
        old=prior["intervals"][k+"_minus_B"]
        if (
            abs(series[-1]["lower"]-old["range"][0])>1e-13
            or abs(series[0]["lower"]-old["observed"])>1e-13
        ):
            raise ValueError("different endpoints")
    first={k:next((t["extras"] for t in seq if t["feasible"]<0),None) for k,seq in reports.items()}
    result=dict(against="B",missing=token,series=reports,first_negative=first,code=h.rg.sha(Path(__file__)))
    print(h.save(out/"tipping.json",result),first,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    p.add_argument("token")
    os.umask(0o077)
    run(**vars(p.parse_args()))
