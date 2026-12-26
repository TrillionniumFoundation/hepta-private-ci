"""Find candidate prices with LP, then certify each price independently using integer arithmetic."""
from hashlib import sha256
from pathlib import Path
import json
import sys
import zlib

import numpy as np
import scipy
from scipy.optimize import linprog

from . import menu as b

a,f,t,check,HERE=b.a,b.f,b.t,b.check,b.HERE
G,M,Q0,LIMIT=b.G,b.M,b.Q0,b.LIMIT
PRICE=10**8
FILES=("PLAN.md","__init__.py","risk.py","risk.cc","test_risk.py","menu.py","test_menu.py","fit.py",
       "test_fit.py","../student_teacher_pollution/worst.cc","../student_teacher_recheck/fit.py",
       "../student_teacher_recheck/selection.json","../student_teacher_recheck/audit.json",
       "../student_teacher_duo/selection.json","../student_teacher_likelihood/dynamic.py",
       "../student_teacher_watch/life.py")


def identity():
    return {s:sha256((HERE/s).read_bytes()).hexdigest() for s in FILES}


def upper(data,m,weights):
    # If w is a nonnegative dual coefficient, the scaled objective is
    #   (L*G) J <= -L*fee + alpha*sum(w) + sum max(L*F - g * dot(w,b)/G).
    # Integer form below multiplies by an extra G, with the denominator PRICE for w.
    check(1<=m<=M and all(v>=0 and len(hits)>=m for v,hits in weights))
    total=G*(LIMIT*sum(v for v,_ in weights)-PRICE*data["fees"][m-1][0])
    for j in range(m):
        penalty=sum(v*hits[j] for v,hits in weights)
        total+=max(PRICE*G*value[1]-penalty*data["gates"][u][0]
                   for u,value in data["actions"][j].items())
    return -((-total)//(PRICE*G))


def minimize(data,frontier,m,rows):
    cuts=len(rows)
    count=sum(map(len,frontier[:m]))
    mat=np.zeros((count,cuts+m),dtype=float)
    target=np.empty(count,dtype=float)
    cursor=0
    for j,ids in enumerate(frontier[:m]):
        sl=slice(cursor,cursor+len(ids))
        rates=np.array([data["gates"][u][0]/G for u in ids])
        for i,row in enumerate(rows):
            mat[sl,i]=-rates*(row[j]/G)
        mat[sl,cuts+j]=-1
        target[sl]=[-data["actions"][j][u][1]/G for u in ids]
        cursor+=len(ids)
    check(cursor==count)
    # Start with a stochastic upper relaxation. The multipliers alone are needed.
    sol=linprog([LIMIT/G]*cuts+[1.]*m,A_ub=mat,b_ub=target,
                method="highs",options={"dual_feasibility_tolerance":1e-9,"primal_feasibility_tolerance":1e-9})
    check(sol.success)
    prices=[max(0,round(v*PRICE)) for v in sol.x[:cuts]]
    charges=[sum(row[j]*p for row,p in zip(rows,prices,strict=True)) for j in range(m)]
    dual=upper(data,m,list(zip(prices,rows,strict=True)))
    return prices,charges,dual


def best_table(data,frontier,charges,scale):
    out=[]
    for j,cost in enumerate(charges):
        def key(u):
            hit=data["gates"][u][0]
            gross=data["actions"][j][u][1]
            return PRICE*PRICE*G*gross-scale*cost*hit,-hit,u
        out.append(max(frontier[j],key=key))
    return out


def estimate(data,rows,rule):
    rates=[data["gates"][u][0] for u in rule]
    return max(sum(p*q for p,q in zip(row,rates)) for row in rows)//G


def propose(data,frontier,charges,rows):
    # Locate the breakpoint on this ray, with a small margin for transition error.
    low=0
    high=PRICE
    proposed=best_table(data,frontier,charges,high)
    target=LIMIT-10000
    while estimate(data,rows,proposed)>target and high<16*PRICE:
        low,high=high,high*2
        proposed=best_table(data,frontier,charges,high)
    if estimate(data,rows,proposed)>target:
        return proposed
    while low+1<high:
        middle=(low+high)//2
        candidate=best_table(data,frontier,charges,middle)
        if estimate(data,rows,candidate)<=target:
            high,proposed=middle,candidate
        else:
            low=middle
    return proposed


def assess(fn,model,rule):
    gates=[model["gates"][u] for u in rule]
    solved,path=a.solve(fn,model["table"],model["scenario"],model["thresholds"],gates,Q0)
    laws=b.account(model["data"],rule)
    delta=f.resource(laws)
    value=[sum(model["actions"][j][u][i] for j,u in enumerate(rule))-model["fees"][len(rule)-1][1-i]
           for i in (0,1)]
    check(delta==value)
    feasible=solved["interval"][1]<=LIMIT and laws[b.O]["active"][0]>=60*G
    return dict(rule=list(rule),feasible=feasible,laws=laws,resource=delta,adversary=solved),path


def key(item):
    check(item["feasible"])
    return (item["resource"][0],item["laws"][b.O]["active"][0],-len(item["rule"]))


def choose(fn,data):
    trials={}
    def evaluate(rule):
        signature=tuple(rule)
        if signature not in trials:
            trials[signature]=assess(fn,data,rule)
        return trials[signature]
    controls={tag:evaluate(rule)[0] for tag,rule in data["controls"].items()}
    check(all(row["feasible"] for row in controls.values()))
    selected=max(controls.values(),key=key)
    # A legal policy with unconditional gates determines a first admissible cut.
    witness=[b.NOW]*M
    evaluate(witness)
    frontier=[b.hull(z,data["gates"]) for z in data["actions"]]
    store={}
    def keep(rule):
        report,path=evaluate(rule)
        view=report["adversary"]
        name=view["digest"]
        if name not in store:
            store[name]=dict(rule=list(rule),weights=view["weights"],packed=zlib.compress(path,9).hex())
        return name
    seed=keep(witness)
    summaries={}
    schedules={}
    for m in list(range(M,0,-1)):
        names=[seed]
        scores=[]
        best=None
        previous=None
        for step in range(5):
            rows=[store[name]["weights"] for name in names]
            prices,charges,bound=minimize(data,frontier,m,rows)
            if best is None or bound<best["upper"]:
                best=dict(upper=bound,weights={u:v for u,v in zip(names,prices,strict=True) if v})
            if best["upper"]<key(selected)[0]:
                break
            rule=propose(data,frontier,charges,rows)
            report,path=evaluate(rule)
            if report["feasible"]:
                if key(report)>key(selected):
                    selected=report
                if previous is None or key(report)>key(previous):
                    previous=report
            scores.append(dict(rule=rule,nominal=estimate(data,rows,rule),risk=report["adversary"]["interval"],
                               resource=report["resource"],passed=report["feasible"]))
            name=keep(rule)
            if name in names:
                break
            names.append(name)
        summaries[m]=dict(certificate=best,iterations=scores)
        if scores:
            schedules[m]=charges
        print("timeout",m,"upper",best["upper"],"best",key(selected)[0],"plans",len(scores),
              file=sys.stderr,flush=True)
    # Bisection with actual worst risk recomputed from scratch on every proposal.
    # Retain the best feasible one even if the LP search missed an active constraint.
    for m,charges in schedules.items():
        if summaries[m]["certificate"]["upper"]<key(selected)[0] or not max(charges):
            continue
        low,high=0,2*PRICE
        while low+1<high:
            middle=(low+high)//2
            rule=best_table(data,frontier,charges,middle)
            report,_=evaluate(rule)
            if report["adversary"]["interval"][1]<=LIMIT:
                high=middle
                if report["feasible"] and key(report)>key(selected):
                    selected=report
            else:
                low=middle
    upper_bound=max(v["certificate"]["upper"] for v in summaries.values())
    used={u for item in summaries.values() for u in item["certificate"]["weights"]}
    check(key(selected)[0]<=upper_bound)
    return dict(controls=controls,selected=selected,upper=upper_bound,gap=upper_bound-key(selected)[0],
                details=summaries,cuts={u:v for u,v in store.items() if u in used},evaluated=len(trials),
                frontier=list(map(len,frontier)))


def run(raw,base,packet):
    start=t.start()
    files=identity()
    model=b.inputs(raw,base,packet)
    clock=dict(input=t.elapsed(start))
    with a.compiled() as (fn,binary):
        mark=t.start()
        results=choose(fn,model)
        clock["selection"]=t.elapsed(mark)
        mark=t.start()
        stress={q:b.stress(fn,model,results["selected"]["rule"],q) for q in f.a.DELTAS}
        clock["sensitivity"]=t.elapsed(mark)
    check(stress[Q0]["pass_both"] and files==identity())
    clock["total"]=t.elapsed(start)
    return dict(files=files,price_scale=PRICE,grid=G,scipy=scipy.__version__,compiler=binary,
                sensitivity=stress,**results),clock


if __name__=="__main__":
    data,clock=run(*(Path(v).read_bytes() for v in sys.argv[2:5]))
    with Path(sys.argv[1]).open("x") as report:
        print(json.dumps(clock,sort_keys=True,indent=2),file=report)
    print(json.dumps(data,sort_keys=True,indent=2))
