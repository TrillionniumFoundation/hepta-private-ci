"""Same retained time policies and prices, with the revised observation tests."""
from fractions import Fraction as Q
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import json
import sys

from . import verify as v
from . import bounds as b
from ..student_teacher_ratio import price as base
from ..student_teacher_survey import check as other

HERE,g,check,t=v.HERE,base.g,v.check,base.t
FILES=("PLAN.md","fit.json","verified.json","bounds.py","verify.py","price.py","test_price.py",
       "../student_teacher_ratio/price.json","../student_teacher_ratio/price.py",
       "../student_teacher_slope/selection.json","../student_teacher_pilot/price.json")


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


@lru_cache(None)
def tested(n,level,step):
    cutoff=b.cutoff(n,level,step)
    basic=Q(step+1,step)
    value=v.mul(v.power(level,n),v.power(basic,-cutoff))
    check(1024*value[1]<=v.S<1024*value[0]*basic)
    return cutoff


@lru_cache(None)
def rate(n,q,cut,step,reverse):
    exp=b.exponent(n,q,cut,reverse,step)
    upper=b.p.probability(exp[1])
    exact=v.mul(v.power(q,n),v.power(Q(step+1,step),cut-1 if reverse else -cut))
    check(v.ratio(exact)==upper)
    return Q(upper,v.R)


def risks(model,n,share,cut):
    if cut==g.OFF:
        return Q(0),Q(0)
    x=rate(n,b.p.point(model["upper"],share),cut,model["step"],False)
    y=rate(n,b.p.point(model["inverse"],share),cut,model["step"],True)
    check(0<=1-y<=x<=1)
    return 1-y,x


def decide(model,n,k,delta,fees,tariffs):
    limits={}
    for tag in g.FROZEN:
        if tag+delta>100 or 64*k*tariffs[tag]<=fees:
            limits[tag]=g.OFF
            continue
        u=b.p.point(model["upper"],Q(tag+delta,100))
        target=tested(n,u,model["step"])
        limits[tag]=target if target<=max(model["score"])*n else g.OFF
    check(g.OFF in limits.values() or limits[75]<limits[90])
    return limits


def score(model,n,k,delta,fees,tariffs,policy):
    choices=decide(model,n,k,delta,fees,tariffs)
    net=[g.floor(tariffs[x]-fees/(64*k)) if choices[x]!=g.OFF else None for x in g.FROZEN]
    bounds=[]
    for pct in g.POP:
        prior=Q(pct,100)
        any_=risks(model,n,prior,min(choices.values()))
        high=risks(model,n,prior,choices[90])
        check(pct>75+delta or any_[1]<=Q(1,1024))
        check(pct>90+delta or high[1]<=Q(1,1024))
        forecast=max(Q(pct-delta,100),Q(0))
        gains=[g.score(policy,x,forecast) for x in g.FROZEN]
        if choices[75]==g.OFF:
            check(any_==high)
            gains[0]=gains[1]
        margin=other.lower(any_,high,*gains)
        check(margin==g.robust(*gains,any_,high))
        bounds.append([g.floor(x) for x in (*any_,*high,margin-fees/(64*k))])
    return dict(cuts=list(choices.values()),net=net,power=bounds)


def grid(model,n,policy,fees,capacity):
    tables=g.preflight(policy)
    wire,clock,paid=g.bill(n,capacity,Q(fees["tree"]))
    entries={}
    for k in g.K:
        entries[k]={delta:score(model,n,k,delta,paid,tables,policy) for delta in g.DROP}
    gains=sum(int(row[-1]>0) for group in entries.values() for blk in group.values() for row in blk["power"])
    return dict(wire=str(wire),cpu=str(clock),charge=str(paid),positive=gains,application=entries,
                minimum={x:64*(paid//(tables[x]*4096)+1) for x in g.FROZEN})


def comparison(records,old):
    stats=[0,0,0]
    wins=losses=0
    for n in g.N:
        for k in g.K:
            for drop in g.DROP:
                first=old[str(n)]["application"][str(k)][str(drop)]["power"]
                second=records[n]["application"][k][drop]["power"]
                for v1,v2 in zip(first,second,strict=True):
                    a,z=v1[-1],v2[-1]
                    stats[int(z>a)-int(z<a)+1]+=1
                    wins+=int(z>0>=a)
                    losses+=int(a>0>=z)
    check(sum(stats)==875)
    return dict(less=stats[0],equal=stats[1],greater=stats[2],wins=wins,losses=losses)


def run():
    stamp=t.start()
    files=identity()
    policy=v.read("../student_teacher_slope/selection")
    proof=v.read("verified")
    models=v.read("fit")
    check(proof["source"]==files["fit.json"])
    prior=v.read("../student_teacher_ratio/price")["options"]
    costs=v.read("../student_teacher_pilot/price")
    results={}
    for tag,record in models["results"].items():
        extra=proof["results"][tag]["first"]
        check(extra==record["after"]["first"] and extra not in g.N)
        price={}
        for size in (0,166,304):
            cells={n:grid(record["model"],n,policy,costs,size) for n in (*g.N,extra)}
            price[size]=dict(cases=cells,extra=extra,positive=sum(cells[n]["positive"] for n in g.N),
                             comparison=comparison(cells,prior[str(size)]["records"]))
        results[tag]=price
    check(files==identity())
    return dict(files=files,results=results,sizes=(*g.N,extra),grid=g.R,shares=g.POP,
                columns=["all_low","all_high","ninety_low","ninety_high","net_lower"]),dict(total=t.elapsed(stamp))


if __name__=="__main__":
    result,clock=run()
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
