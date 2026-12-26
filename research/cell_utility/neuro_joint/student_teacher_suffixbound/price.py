"""Reprice the original two-tier controls using only the uniform suffix adjustment."""
from fractions import Fraction as Q
from functools import lru_cache
from hashlib import sha256
from math import ceil,log,log1p
import json
from pathlib import Path
import sys

from . import fit as f
from ..student_teacher_balance import price as old

s,v,t,HERE,check=f.s,f.v,f.t,f.HERE,f.check
g=old.g
FILES=("PLAN.md","fit.json","verified.json","price.py","test_price.py",
       "../student_teacher_round/price.json","../student_teacher_round/polish.json",
       "../student_teacher_balance/price.py","../student_teacher_survey/gate.py",
       "../student_teacher_slope/selection.json","../student_teacher_pilot/price.json")


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def coefficients(n,table):
    width=table["scale"]
    candidates=[(int(k),record["bounds"]) for k,record in table["results"].items() if int(k)<=n]
    chosen=[min((item[j]["consistent"],k) for k,item in candidates) for j in (0,1)]
    return tuple(Q(x,width) for x,k in chosen),[k for x,k in chosen]


def means(model,percent):
    return tuple(Q((100-percent)*row[0]+percent*row[1],100*s.D) for row in (model["upper"],model["inverse"]))


@lru_cache(None)
def threshold(n,u,x):
    c=ceil((n*log(u)+log(x)+log(1024))/log1p(1/1024))
    z=v.mul(f.contribution(u,x,n),v.power(s.BASE,-c))
    check(z[1]*1024<=v.S<z[0]*s.BASE*1024)
    return c


@lru_cache(None)
def interval(n,cut,avg,factors):
    if cut==g.OFF:
        return Q(0),Q(0)
    u,y=avg
    x,b=factors
    false=v.mul(f.contribution(u,x,n),v.power(s.BASE,-cut))
    miss=v.mul(f.contribution(y,b,n),v.power(s.BASE,cut-1))
    low=1-Q(v.ratio(miss),v.R)
    high=Q(v.ratio(false),v.R)
    check(0<=low<=high<=1)
    return low,high


def blocks(n,k,drop,model,factors,fee,policy,prices):
    gates={}
    for tag in g.FROZEN:
        point=tag+drop
        if point>100 or 64*k*prices[tag]<=fee:
            gates[tag]=g.OFF
            continue
        c=threshold(n,means(model,point)[0],factors[0])
        gates[tag]=c if c<=n*max(model["score"]) else g.OFF
    check(g.OFF in gates.values() or gates[75]<gates[90])
    pay=[g.floor(prices[x]-fee/(64*k)) if gates[x]!=g.OFF else None for x in g.FROZEN]
    values=[]
    for pct in g.POP:
        avg=means(model,pct)
        complete=interval(n,min(gates.values()),avg,factors)
        high=interval(n,gates[90],avg,factors)
        check(pct>75+drop or complete[1]<=Q(1,1024))
        check(pct>90+drop or high[1]<=Q(1,1024))
        future=max(Q(0),Q(pct-drop,100))
        gains=[g.score(policy,x,future) for x in g.FROZEN]
        if gates[75]==g.OFF:
            check(complete==high)
            gains[0]=gains[1]
        minimum=g.robust(*gains,complete,high)
        check(minimum==old.other.lower(complete,high,*gains))
        values.append([g.floor(z) for z in (*complete,*high,minimum-fee/(64*k))])
    return dict(cuts=list(gates.values()),net=pay,power=values)


def grid(n,model,table,policy,cost,config,digest,body):
    rates=g.preflight(policy)
    wire,cpu,fee=g.bill(n,config,Q(cost["tree"]))
    factors,lengths=coefficients(n,table)
    records={}
    count=0
    for k in g.K:
        stages={}
        for delta in g.DROP:
            row=blocks(n,k,delta,model,factors,fee,policy,rates)
            stages[delta]=row
            data=g.HEADER.pack(12,delta,n,k,*row["cuts"])+body
            check(len(data)==166)
            digest.update(data)
            count+=sum(x[-1]>0 for x in row["power"])
        records[k]=stages
    return dict(wire=str(wire),cpu=str(cpu),charge=str(fee),positive=count,application=records,
                minimum={x:64*(fee//(rates[x]*4096)+1) for x in g.FROZEN},suffix=lengths)


def run():
    stamp=t.start()
    files=identity()
    verify=s.read("verified")
    check(verify["files"]["fit.json"]==files["fit.json"])
    fit=s.read("fit")
    model=s.seed()
    body=bytes.fromhex(s.read("../student_teacher_round/polish")["packet"])
    extra=min(row["n"] for row in verify["results"].values())
    counts=(*g.N,extra)
    control=s.read("../student_teacher_round/price")["results"]["1024"]["options"]
    policy=s.read("../student_teacher_slope/selection")
    fees=s.read("../student_teacher_pilot/price")
    plans={}
    for size in (0,166,304):
        digest=sha256()
        result={n:grid(n,model,fit,policy,fees,size,digest,body) for n in counts}
        baseline=old.comparison(result,control[str(size)]["records"])
        plans[size]=dict(records=result,config=digest.hexdigest(),baseline=baseline,
                         positive=sum(result[n]["positive"] for n in g.N))
    check(files==identity())
    return dict(files=files,extra=extra,options=plans,unit=g.R,shares=g.POP,version=12,
                columns=["all_low","all_high","ninety_low","ninety_high","net_lower"]),dict(total=t.elapsed(stamp))


if __name__=="__main__":
    result,clock=run()
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
