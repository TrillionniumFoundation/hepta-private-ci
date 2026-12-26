"""Exhaustively check each conditional branch against the exact support plane."""

import argparse
from fractions import Fraction as Q
from itertools import product
import math
import os

import numpy as np

import fit_policy as fp
import holdout as h
import study as s


MODES=("S","E","D","J2")
BITS=range(4)
TICKETS=1<<48
SCALE=1<<52
EDIT=tuple(m for m in range(16) if m.bit_count()<=2)


def programs(mode):
    for m in EDIT:
        yield (0,m)
    for f in (1,2):
        for a,b,c,d in product((0,1,2,4,8,16),repeat=4):
            if mode in ("S","E") and (a!=c or b!=d):
                continue
            if mode in ("S","D") and (a!=b or c!=d):
                continue
            yield (f,a,b,c,d)


def utility(base,test,vis,mask,paid):
    # All arrays use decoded files. Re-select the delivered channels explicitly.
    q=np.column_stack([(test if mask&(1<<k) else base)["quality"][:,vis,k] for k in BITS])
    cost=(paid+mask.bit_count())/128
    net=q.sum(1)/8+q.min(1)/2-cost
    return np.rint(-np.expm1(-4*net)*(SCALE//4)).astype(np.int64)


def moments(base,test):
    rows={}
    for mask in EDIT:
        rows[0,mask,0]=utility(base,test,0,mask,0)
    rows[0,0,1]=utility(base,test,0,0,1)
    for vis in (1,2):
        for mask in (0,1,2,4,8):
            rows[vis,mask,1]=utility(base,test,vis,mask,1)
    for vis in (1,2,3):
        rows[vis,0,2]=utility(base,test,vis,0,2)
    if len(rows)!=25:
        # The three outcomes for the second attempt include the all-success case.
        raise ValueError("event menu")
    sums={}
    where=base["root"]*64+base["band"]*16+base["signal"]*4+base["disagree"]
    for key,value in rows.items():
        stat=np.zeros(256,dtype=np.int64)
        np.add.at(stat,where,value)
        sums[key]=stat.reshape(4,4,4,4).tolist()
    return sums


def vector(sums,b,t,rule,prior):
    f=rule[0]
    contributions=[]
    for z in BITS:
        total=0
        for d in BITS:
            if not f:
                total+=64*sums[0,rule[1],0][b][t][z][d]
                continue
            total+=8*sums[0,0,1][b][t][z][d]
            case=1+int(z&f!=0)+2*int(d&f!=0)
            edit=rule[case]
            if edit==16:
                total+=7*sums[f,0,2][b][t][z][d]
                total+=49*sums[3,0,2][b][t][z][d]
            else:
                total+=56*sums[f,edit,1][b][t][z][d]
        contributions.append(total)
    if prior:
        mass=sum(contributions)
        return tuple(32*v+mass for v in contributions)
    return tuple(contributions)


def ratio(pair):
    return Q(int(pair[0]),int(pair[1]))


def check_group(sums,counts,b,mode,report,prior=True):
    n=[(32*int(v)+int(sum(counts)) if prior else int(v)) for v in counts]
    if min(n)<=0 or report["mode"]!=mode:
        raise ValueError("law")
    lottery=report["support"]
    w=[ratio(i["weight"]) for i in lottery]
    ticket=[Q(i["tickets"],TICKETS) for i in lottery]
    if sum(w)!=1 or min(w)<=0 or sum(ticket)!=1 or min(ticket)<0:
        raise ArithmeticError("lottery")
    def mixed(probs):
        x=[Q() for _ in BITS]
        for prob,c in zip(probs,lottery,strict=True):
            if len(c["actions"])!=4:
                raise ArithmeticError("subgroups")
            for t,r in enumerate(c["actions"]):
                v=vector(sums,b,t,r,prior)
                for j in BITS:
                    x[j]+=prob*v[j]/(n[j]*SCALE*64)
        inside=sum(c*y*(1-y) for c,y in zip(n,x,strict=True))/sum(n)
        return x,inside*(1-inside)
    x,optimum=mixed(w)
    _,realized=mixed(ticket)
    if (optimum!=ratio(report["optimum"]) or float(realized)!=report["realized"]
        or float(optimum-realized+Q(4,1<<53))!=report["bound"] or report["bound"]>1e-10):
        raise ArithmeticError("independent valuation")
    # The derivative applied to a total in cell j contains law[j]/n[j].
    # This is independent of j, so the same denominator is dropped for all actions.
    factor=math.lcm(*(v.denominator for v in x))
    slope=[int(factor*(1-2*v)) for v in x]
    available=tuple(programs(mode))
    if len(available)!={"J2":2603,"E":83,"D":83,"S":23}[mode]:
        raise ValueError("branch count")
    ties=[]
    for t in BITS:
        scores={r:sum(x*y for x,y in zip(vector(sums,b,t,r,prior),slope,strict=True)) for r in available}
        peak=max(scores.values())
        ties.append(sum(v==peak for v in scores.values()))
        if any(scores[tuple(c["actions"][t])]!=peak for c in lottery):
            raise ArithmeticError("non-optimal direction")
    return dict(ties=ties,checked=len(available)*4,anchors=len(w),
                optimum=float(optimum),loss=float(optimum-realized))


def check_model(base,test,decisions,prior=True):
    sums=moments(base,test)
    bins=np.bincount(4*base["root"]+base["signal"],minlength=16).reshape(4,4)
    return {m:[check_group(sums,bins[j],j,m,decisions[m][j],prior)
               for j in BITS] for m in decisions}


def run(version):
    pricing=fp.read(version)
    _,base,binding=fp.dev()
    if pricing["dev"]!=binding:
        raise ValueError("visible signals")
    records={}
    for seed in fp.PARENTS:
        model=pricing["rows"][seed]
        test=h.bundle(fp.OUT/"dev"/(seed+".npz"),model["cache"])
        records[seed]=check_model(base,test,model["policies"])
    total=sum(x["checked"] for row in records.values() for arr in row.values() for x in arr)
    result=dict(verified=total,version=version,rows=records,source=s.sha(__file__))
    print(h.save(fp.OUT/"support.json",result),total,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("pricing")
    os.umask(0o077)
    run(p.parse_args().pricing)
