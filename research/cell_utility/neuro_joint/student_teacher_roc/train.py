"""Choose a feasible fixed bitset. Bound all randomized fixed signals separately."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns,process_time_ns
import json
import sys
import zlib

from . import curve as c
from ..student_teacher_pilot import solve as s
from ..student_teacher_decide import train as d

a,b,check=d.a,c.b,c.check
HERE=Path(__file__).parent
FILES=("PLAN.md","__init__.py","curve.py","test_curve.py","train.py","test_train.py",
       "../student_teacher_pilot/selection.json","../student_teacher_pilot/tree.py",
       "../student_teacher_pilot/solve.py","../student_teacher_decide/selection.json",
       "../student_teacher_decide/laws.json","../student_teacher_decide/train.py",
       "../student_teacher_decide/power.py")
ERROR=2*b.LAST*b.EPOCH*a.EPS


def identity():
    return {name:sha256((HERE/name).read_bytes()).hexdigest() for name in FILES}


def at():
    return perf_counter_ns(),process_time_ns()


def elapsed(stamp):
    return dict(wall=perf_counter_ns()-stamp[0],cpu=process_time_ns()-stamp[1])


def counts(rates):
    h=rates["hidden"][0]
    i=rates["independent"][1]
    z=rates["sizes"][1]
    return h,i,z


def rule(policy,rates):
    h,i,z=counts(rates)
    use=b.summary(policy,h)["active"]
    first=b.summary(policy,i)
    other=b.summary(policy,z)
    return use-first["sent"],max(first["declare"],other["declare"])


def incumbent():
    previous=json.loads((s.HERE/"selection.json").read_bytes())
    rates,token=s.rates()
    check(previous["files"]==s.identity() and rates==previous["rates"])
    active=previous["adaptive"]
    old=json.loads((d.HERE/"selection.json").read_bytes())
    table=old["levels"]["5"]["tables"]["hidden"]
    check(table["digest"]==token and table["rates"]==rates)
    policy=active["selected"]["policy"]
    score,risk=rule(policy,rates)
    check(risk<=b.LEVEL and s.floor(score)==active["lower"])
    return dict(score=score,rates=rates,policy=policy,penalty=Q(active["penalty"]),
                pos=None,body=bytes.fromhex(table["bits"]))


def propose(rates):
    h,i,z=counts(rates)
    if h<=max(i,z) or min(i,z)<=0 or h>=b.SCALE:
        return None
    base=b.evaluate(h,i,Q(0))
    score,risk=rule(base["policy"],rates)
    if risk>b.LEVEL:
        # Conservative penalty search if the second independent law is more likely to test positive.
        _,base,_=b.search(h,max(i,z),rounds=24)
        score,risk=rule(base["policy"],rates)
    if risk>b.LEVEL:
        return None
    return dict(score=score,rates=rates,policy=base["policy"],penalty=base["penalty"])


def choose(first,root,curves,order):
    best=first
    attempted=feasible=0
    for neg,j,_,_ in sorted(root):
        if Q(-neg,c.UNIT)+ERROR<=best["score"]:
            break
        cutoff=j+1
        rates={kind:d.interval(Q(row[cutoff],a.TOTAL)) for kind,row in zip(a.KINDS,curves,strict=True)}
        attempted+=1
        trial=propose(rates)
        if trial is not None:
            feasible+=1
            if trial["score"]>best["score"]:
                trial.update(pos=cutoff,body=d.encode(order[:cutoff]))
                best=trial
    return best,dict(attempted=attempted,feasible=feasible)


def baseline(values):
    best=None
    total=0
    for t in range(1,b.LAST+1):
        for j in range(t+2):
            policy=b.fixed(t,j)
            score,risk=rule(policy,values)
            if risk<=b.LEVEL:
                total+=1
                if best is None or score>best[0]:
                    best=(score,t,j,policy)
    score,t,j,policy=best
    return dict(feasible=total,lower=s.floor(score),trials=t,minimum=j,
                solution=s.certificate(policy,values))


def coverage(best):
    record=s.certificate(best["policy"],best["rates"])
    for kind in ("independent","sizes"):
        check(record["states"][kind]["declare"][1]<=b.LEVEL*s.GRID)
    check(s.floor(best["score"])==record["states"]["hidden"]["active"][0]
          -record["states"]["independent"]["sent"][1] or
          s.floor(best["score"])==record["states"]["hidden"]["active"][0]
          -record["states"]["independent"]["sent"][1]+1)
    return record


def run(raw):
    files=identity()
    started=at()
    rows=d.load(raw)
    prior=incumbent()
    order=c.order(rows[0],rows[2])
    curves=c.ranges(rows,order,a.TOTAL)
    h,i=curves[0],curves[2]
    check(all(hj>=ij for hj,ij in zip(h,i,strict=True)))
    clock=dict(inputs=elapsed(started))
    stamp=at()
    root=c.cover(h,i,a.TOTAL)
    clock["cover"]=elapsed(stamp)
    stamp=at()
    best,search=choose(prior,root,curves,order)
    clock["search"]=elapsed(stamp)
    stamp=at()
    upper,plan,location=c.refine(h,i,a.TOTAL,root,best["score"],ERROR)
    check(best["score"]>=prior["score"] and best["score"]<=upper)
    clock["split"]=elapsed(stamp)
    stamp=at()
    certificate=coverage(best)
    fixed=baseline(best["rates"])
    body=best["body"]
    check(len(body)==d.SIZE)
    selected=[j for j,v in enumerate(d.read(body)) if v]
    for key,row in zip(a.KINDS,rows,strict=True):
        check(best["rates"][key]==d.interval(Q(sum(row[j] for j in selected),a.TOTAL)))
    clock["verify"]=elapsed(stamp)
    record=dict(files=files,order=c.digest(order),scale=s.GRID,probability_grid=b.SCALE,signal=body.hex(),
                origin=best["pos"],digest=a.x.digest(body),active=len(selected),compressed=len(zlib.compress(body,9)),
                baseline=s.floor(prior["score"]),lower=s.floor(best["score"]),penalty=str(best["penalty"]),
                rates=best["rates"],adaptive=certificate,fixed=fixed,search=search,correction=str(ERROR),
                upper=s.ceil(upper),gap=s.ceil(upper-best["score"]),cover=plan,location=location)
    check(files==identity())
    clock["all"]=elapsed(started)
    return record,clock


if __name__=="__main__":
    result,cost=run(Path(sys.argv[2]).read_bytes())
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(cost,sort_keys=True,indent=2),file=out)
    print(json.dumps(result,sort_keys=True,indent=2))
