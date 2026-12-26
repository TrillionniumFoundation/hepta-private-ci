"""Fixed-cut certificate for the full menus. Select only after exact conditional testing."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import sys

from . import model as m

a,b,t,f,G,M,check,HERE=m.a,m.b,m.t,m.f,m.G,m.M,m.check,m.HERE
pricing=m.margin.prior.d.f
P=pricing.PRICE
TIERS=dict(single=a.ONCE,double=a.TWICE,adaptive=a.WINDOW)
FILES=("PLAN.md","__init__.py","gates.py","test_gates.py","model.py","test_model.py",
       "fit.py","test_fit.py","../student_teacher_discrete/selection.json",
       "../student_teacher_discrete/audit.json","../student_teacher_adaptive/fit.py",
       "../student_teacher_adaptive/menu.py","../student_teacher_adaptive/risk.cc",
       "../student_teacher_recheck/lifetime.cc","../student_teacher_recheck/fit.py")


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def portions(info,top):
    return dict(gates=info["gates"],fees=info["fees"],
                actions=[{key:item for key,item in row.items() if key.mode<=top} for row in info["actions"]])


def slopes(front,actions,rate,basis):
    check(rate[front[0]][0]==0 and basis>0)
    return [(Q(P*G*(actions[v][1]-actions[u][1]),basis*(rate[v][0]-rate[u][0])),
             basis*(rate[v][0]-rate[u][0])) for u,v in zip(front,front[1:])]


def charge(points):
    budget=G*b.LIMIT
    for rate,amount in sorted(points,reverse=True):
        budget-=amount
        if budget<=0:
            return round(rate)
    return 0


def relax(info,top,basis):
    data=portions(info,top)
    choices=[]
    points=[]
    cert=[]
    for j,row in enumerate(data["actions"]):
        front=b.hull(row,data["gates"])
        choices.append(front)
        points.extend(slopes(front,row,data["gates"],basis[j]))
        price=charge(points)
        upper=pricing.upper(data,j+1,[(price,basis)])
        cert.append(dict(price=price,upper=upper,actions=len(row),frontier=len(front)))
    return dict(barrier=max(r["upper"] for r in cert),certificates=cert),choices


def propose(info,basis,front,n,price):
    # Exact reduced scores, conservative tie break. Convex hull is for search only.
    table=[]
    for j in range(n):
        def key(gate):
            chance=info["gates"][gate][0]
            gain=info["actions"][j][gate][1]
            return gain*P*G-price*chance*basis[j],-chance,gate
        table.append(max(front[j],key=key))
    return table


def train(fn,model,info):
    q=info["delta"]
    old=m.score(fn,model,info,model["previous"])
    unconditional=[a.Gate(a.NOW)]*M
    witness=m.risk(fn,model,info,unconditional)
    basis=witness["weights"]
    seen={tuple(old["rule"]):old}
    def evaluate(rule):
        key=tuple(rule)
        if key not in seen:
            seen[key]=m.score(fn,model,info,rule)
        return seen[key]
    if q==a.LEVELS[0]:
        check(old["feasible"] and old["resource"]==model["reference"]["resource"])
    winner=old if old["feasible"] else None
    reports={}
    for name,tag in TIERS.items():
        start=len(seen)
        result,frontier=relax(info,tag,basis)
        # Single table is already proven optimal at 1%. At each enlarged menu, try
        # the most promising cutoff and keep the strongest feasible prior table.
        n=1+max(range(M),key=lambda i:result["certificates"][i]["upper"])
        if not (tag==a.ONCE and q==a.LEVELS[0]):
            at=result["certificates"][n-1]["price"]
            def trial(amount):
                nonlocal winner
                row=evaluate(propose(info,basis,frontier,n,amount))
                if row["feasible"] and (winner is None or pricing.key(row)>pricing.key(winner)):
                    winner=row
                return row["adversary"]["interval"][1]<=b.LIMIT
            low=0
            high=max(1,at)
            while not trial(high):
                low,high=high,high*2
                check(high<10**7*P)
            for _ in range(18):
                if low+1==high:
                    break
                mid=(low+high)//2
                if trial(mid):
                    high=mid
                else:
                    low=mid
        check(winner is not None and result["barrier"]>=winner["resource"][0])
        result.update(pick=winner,evaluated=len(seen)-start,tried_timeout=n,
                      gap=result["barrier"]-winner["resource"][0])
        reports[name]=result
        print(q,name,n,result["barrier"],winner["resource"],winner["adversary"]["interval"],
              file=sys.stderr,flush=True)
    diagnostics=dict(delay=evaluate([a.delay(v) for v in winner["rule"]]),
                     immediate=evaluate([a.immediate(v) for v in winner["rule"]]))
    return dict(previous=old,basis=witness,tiers=reports,ablation=diagnostics,evaluated=len(seen))


def run(raw,base,packet):
    start=t.start()
    files=identity()
    model=m.setup(raw,base,packet)
    clocks=dict(input=t.elapsed(start),settings={})
    results={}
    with b.a.compiled() as (fn,meta),f.a.compiled() as (future,second):
        for q in a.LEVELS:
            part=t.start()
            cap,duration,next_=f.a.choose(future,model["scenario"],q)
            check(cap and duration[1]<=8 and (next_ is None or next_[0]>8))
            policy=m.prepare(model,q,cap)
            times=dict(prepare=t.elapsed(part))
            point=t.start()
            case=train(fn,model,policy)
            case.update(cap=cap,duration=f.span(duration),adjacent=f.span(next_) if next_ else None,
                        original_duration=f.span(f.a.lifetime(future,model["scenario"],q,b.CAP,63)))
            # The original threshold is held fixed only for stress, while "previous"
            # above reprices the original decision table under this level's legal cap.
            times["solver"]=t.elapsed(point)
            clocks["settings"][q]=times
            results[q]=case
            del policy
        main=results[a.PRIMARY]["tiers"]["adaptive"]["pick"]["rule"]
        stress={}
        part=t.start()
        for q in f.a.DELTAS:
            info=dict(delta=q,catalog=a.catalog(model["laws"],model["thresholds"],q))
            risk=m.risk(fn,model,info,main)
            life=f.span(f.a.lifetime(future,model["scenario"],q,results[a.PRIMARY]["cap"],63))
            stress[q]=dict(risk=risk["interval"],duration=life,
                           passed=risk["interval"][1]<=b.LIMIT and life[1]<=8*G)
        clocks["stress"]=t.elapsed(part)
    check(files==identity())
    clocks["total"]=t.elapsed(start)
    return dict(files=files,compiler=meta,lifetime=second,price=P,grid=G,denominator=a.D,
                levels=results,main=a.PRIMARY,stress=stress),clocks


if __name__=="__main__":
    record,clocks=run(*(Path(v).read_bytes() for v in sys.argv[2:5]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clocks,sort_keys=True,indent=2),file=out)
    print(json.dumps(record,sort_keys=True,indent=2))
