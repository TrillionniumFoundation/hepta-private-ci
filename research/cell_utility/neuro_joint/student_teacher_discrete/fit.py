"""Refine the incumbent by exact deterministic enumeration in a shrinking gap."""
from hashlib import sha256
from pathlib import Path
import json
import sys

from . import join as j

c=j.c
B,G,M,P,check,t,HERE,f=c.B,c.G,c.M,c.P,c.check,c.t,c.HERE,c.f
FILES=("PLAN.md","__init__.py","cuts.py","test_cuts.py","join.py","test_join.py","fit.py","test_fit.py",
       "../student_teacher_adaptive/selection.json","../student_teacher_adaptive/audit.json",
       "../student_teacher_adaptive/verify.py","../student_teacher_adaptive/risk.cc",
       "../student_teacher_adaptive/fit.py","../student_teacher_adaptive/menu.py")


def identity():
    return {s:sha256((HERE/s).read_bytes()).hexdigest() for s in FILES}


def compare(model,left,right):
    check(len(left)==len(right))
    delta=[0,0]
    for menu,l,u in zip(model["actions"],left,right):
        if l==u:
            continue
        for side in (0,1):
            delta[side]+=menu[l][side]-menu[u][1-side]
    return delta


def filter_branch(model,branch,bound,fn,seen,report):
    found,details=j.join(branch,bound)
    report.append(dict(target=bound,summary=details))
    if found is None:
        return None,[]
    feasible=[]
    m=len(branch.table)
    contenders=[]
    for row in found:
        rule=j.unpack(row.code,m)
        key=tuple(rule)
        if feasible and row.score<max(v["resource"][0] for v in feasible):
            break
        if key not in seen:
            if len(seen)>=64:
                return None,[]
            trial,_=f.assess(fn,model,rule)
            check(trial["resource"][1]==row.score)
            seen[key]=trial
        result=seen[key]
        check(result["resource"][1]==row.score)
        contenders.append(dict(rule=rule,cut=row.risk,score=row.score))
        if result["feasible"]:
            feasible.append(result)
    return max(feasible,key=f.key) if feasible else False,contenders


def classify(seen,candidates,model,incumbent):
    rule=incumbent["rule"]
    other=[]
    included=0
    for candidate in candidates:
        path=candidate["rule"]
        item=seen[tuple(path)]
        if path==rule:
            included+=1
            continue
        lower=item["adversary"]["interval"][0]
        deficit=compare(model,rule,path)
        if lower>c.f.LIMIT:
            outcome="risk_violation"
        elif item["laws"][B.O]["active"][1]<60*G:
            outcome="one_violation"
        elif deficit[0]>0:
            outcome="strictly_lower"
        else:
            outcome="overlap"
        other.append(dict(rule=path,result=outcome,paired=deficit))
    return included,other


def solve(fn,model,initial,branches):
    # A uniform dual bound eliminates all other timeouts once the margin is small.
    m=max(branches,key=lambda i:branches[i].hi)
    ceiling=initial["upper"]
    check(m==15)
    bound_other=max(-((-v.hi)//c.UNIT) for i,v in branches.items() if i!=m)
    tests=[]
    seen={}
    active=None
    margin=10000
    while margin<=ceiling-initial["selected"]["resource"][0]:
        chosen,items=filter_branch(model,branches[m],ceiling-margin,fn,seen,tests)
        print(margin,tests[-1]["summary"],len(seen),file=sys.stderr,flush=True)
        if chosen is None:
            break
        if chosen:
            active=chosen
            break
        margin*=4
    if not active or f.key(active)<=f.key(initial["selected"]):
        return dict(best=initial["selected"],proof=False,note="no improvement",search=tests,tested=list(seen.values()))
    lower=active["resource"][0]
    runner,items=filter_branch(model,branches[m],lower,fn,seen,tests)
    if not runner:
        return dict(best=active,proof=False,note="incomplete final list",search=tests,tested=list(seen.values()))
    check(f.key(runner)>=f.key(active))
    included,others=classify(seen,items,model,runner)
    done=included==1 and all(x["result"]!="overlap" for x in others) and bound_other<lower
    return dict(best=runner,proof=done,checked_timeout=m,other_bound=bound_other,search=tests,
                target=lower,remaining=items,alternatives=others,tested=list(seen.values()))


def run(raw,base,packet):
    start=t.start()
    files=identity()
    model,initial,branches=c.data(raw,base,packet)
    clock=dict(input=t.elapsed(start))
    with B.a.compiled() as (fn,meta):
        step=t.start()
        result=solve(fn,model,initial,branches)
        clock["search"]=t.elapsed(step)
        level=t.start()
        stress={q:B.stress(fn,model,result["best"]["rule"],q) for q in B.f.a.DELTAS}
        clock["stress"]=t.elapsed(level)
    check(stress[B.Q0]["pass_both"] and files==identity())
    clock["total"]=t.elapsed(start)
    return dict(files=files,grid=G,compiler=meta,prior=initial["selected"]["resource"],
                upper=initial["upper"],sensitivity=stress,**result),clock


if __name__=="__main__":
    result,clock=run(*(Path(p).read_bytes() for p in sys.argv[2:5]))
    with Path(sys.argv[1]).open("x") as fp:
        print(json.dumps(clock,sort_keys=True,indent=2),file=fp)
    print(json.dumps(result,sort_keys=True,indent=2))
