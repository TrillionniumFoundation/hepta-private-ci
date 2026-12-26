"""Price a 166-byte history packet and bound power using the two fixed exponents."""
from fractions import Fraction as Q
from hashlib import sha256
from functools import lru_cache
from math import ceil,log
import json
from pathlib import Path
import sys

from . import audit as a
from ..student_teacher_survey import gate as g

HERE=a.HERE
c=a.c
check=a.check
FILES=("design.json","audit.json","price.py","audit.py","test_price.py",
       "../student_teacher_survey/gate.py","../student_teacher_suffixbound/price.json",
       "../student_teacher_slope/selection.json","../student_teacher_pilot/price.json")
N=(*g.N,1290,1625)
VERSION=13


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def means(proof,p):
    check(0<=p<=100)
    return tuple(Q(x*(100-p)+y*p,100*a.M) for x,y in (proof["plus"],proof["minus"]))


@lru_cache(None)
def integer(n,mean,r):
    k=ceil((log(1024)+n*log(mean))/log(r))
    x=a.times(a.power(mean,n),a.power(r,-k))
    check(x[1]*1024<=a.S<x[0]*1024*r)
    return k


@lru_cache(None)
def probability(n,k,uv,bases):
    if k==g.OFF:
        return Q(0),Q(0)
    u,v=uv
    left,right=bases
    alpha=a.times(a.power(u,n),a.power(left,-k))
    beta=a.times(a.power(v,n),a.power(right,k-1))
    lo=max(Q(0),1-Q(beta[1],a.S))
    hi=min(Q(1),Q(alpha[1],a.S))
    check(0<=lo<=hi<=1)
    return lo,hi


def gain(lo,hi,r,s):
    # Write total utility as x*r + y*(s-r), with x=P(any) and y=P(high).
    # Evaluate extrema directly after fixing x.
    left,right=lo
    low,high=hi
    check(0<=low<=left<=right<=1 and low<=high<=right)
    if s>=r:
        return min(left*r,right*r)+low*(s-r)
    points=[left,right]+([high] if left<=high<=right else [])
    return min(x*r+min(x,high)*(s-r) for x in points)


def one(n,periods,drift,record,policy,fee,prices,maximum):
    model=record["proof"]
    bases=tuple(map(Q,model["bases"]))
    check(model["plus"][0]<model["plus"][1] and model["minus"][0]>model["minus"][1])
    cuts={}
    for tag in (75,90):
        point=tag+drift
        t=g.OFF
        if point<=100 and 64*periods*prices[tag]>fee:
            t=integer(n,means(model,point)[0],bases[0])
        cuts[tag]=t if t<=n*maximum else g.OFF
    check(g.OFF in cuts.values() or cuts[75]<cuts[90])
    powers=[]
    for rate in g.POP:
        p=means(model,rate)
        low=probability(n,min(cuts.values()),p,bases)
        high=probability(n,cuts[90],p,bases)
        check(rate>75+drift or low[1]<=Q(1,1024))
        check(rate>90+drift or high[1]<=Q(1,1024))
        remaining=max(Q(0),Q(rate-drift,100))
        r,s=[g.score(policy,tag,remaining) for tag in (75,90)]
        if cuts[75]==g.OFF:
            check(low==high)
            r=s
        payment=gain(low,high,r,s)
        check(payment==g.robust(r,s,low,high))
        powers.append([g.floor(low[0]),-g.floor(-low[1]),g.floor(high[0]),-g.floor(-high[1]),
                       g.floor(payment-fee/(64*periods))])
    return dict(cuts=list(cuts.values()),power=powers)


def price():
    clock=c.tick()
    files={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}
    previous=read("../student_teacher_suffixbound/price")["options"]["166"]["records"]
    audited=read("audit")
    design=read("design")
    check(design["chosen"]==audited["chosen"] and audited["source"]==files["design.json"])
    record=design["records"][design["chosen"]]
    maximum=max(a.unpack(record)[1])
    check(record["width"]==VERSION and audited["results"][design["chosen"]]["verified"]==1290)
    body=bytes.fromhex(record["packet"])
    policy=read("../student_teacher_slope/selection")
    prices=g.preflight(policy)
    cost=read("../student_teacher_pilot/price")
    check(g.R==a.R)
    output={}
    configs=sha256()
    for n in N:
        wire,cpu,fee=g.bill(n,166,Q(cost["tree"]))
        base=previous.get(str(n))
        if base:
            check(str(fee)==base["charge"] and str(wire)==base["wire"])
        rows={}
        positive=0
        change=dict(gain=0,loss=0,equal=0,won=0,lost=0)
        for k in g.K:
            stages={}
            for d in g.DROP:
                block=one(n,k,d,record,policy,fee,prices,maximum)
                cfg=g.HEADER.pack(VERSION,d,n,k,*block["cuts"])+body
                check(len(cfg)==166)
                configs.update(cfg)
                stages[d]=block
                if base:
                    old=base["application"][str(k)][str(d)]["power"]
                    for x,y in zip(block["power"],old,strict=True):
                        u,v=x[-1],y[-1]
                        change["gain" if u>v else "loss" if u<v else "equal"]+=1
                        change["won"]+=u>0>=v
                        change["lost"]+=v>0>=u
                positive+=sum(x[-1]>0 for x in block["power"])
            rows[k]=stages
        output[n]=dict(cpu=str(cpu),wire=str(wire),charge=str(fee),application=rows,positive=positive,
                       comparison=change if base else None)
    check(output[1290]["application"][4096][0]["cuts"][0]==record["proof"]["threshold"])
    return dict(files=files,version=VERSION,unit=a.R,config=configs.hexdigest(),records=output,
                rates=g.POP,columns=["any_low","any_high","ninety_low","ninety_high","net_low"]),dict(total=c.clock(clock))


if __name__=="__main__":
    answer,elapsed=price()
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(elapsed,indent=2,sort_keys=True),file=out)
    print(json.dumps(answer,sort_keys=True,separators=(",",":")))
