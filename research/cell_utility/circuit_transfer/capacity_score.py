"""Evaluate sealed allocations by exact class-wise mixing on the target panel."""
from collections import defaultdict
from fractions import Fraction as F
import json
import sys
from verified_graph import HERE,validate,require
from hub_fit import transfers
from capacity_problem import Problem,STOP,FULL,HUB,demand,grouped

ARMS = ("risk","mean","free","two")
CONTROLS = ("mean","two","stop")


def worst(masses):
    require(sum(masses.values())==1 and min(masses.values())>=0,"PMF")
    tail,p = F(0),F(1,20)
    for z,w in sorted(masses.items()):
        q = min(w,p)
        tail += z*q
        p -= q
        if p==0:
            return tail/10  # mean worst r / 200, weight 1/20
    raise ValueError("tail")


def metric(panel,groups,flow,arm):
    total = sum(map(len,groups.values()))
    loads = [0]*(STOP+1)
    wins,calls = F(0),F(0)
    masses = defaultdict(F)
    for (g,tasks),part in zip(groups.items(),flow,strict=True):
        require(len(part)==len(dict(part)) and sum(q for j,q in part)==len(tasks),"quota")
        for j,q in part:
            require(type(q) is int and q>0 and type(j) is int and 0<=j<=STOP and j!=g[0],"assignment")
            loads[j] += q
            if j==STOP:
                masses[0] += F(q,total)
                continue
            require(arm!="stop" and (arm!="two" or j in HUB),"arm")
            prob = F(q,len(tasks))
            for k in tasks:
                y,c = panel.responses[j][k]
                wins += y*prob
                calls += c*prob
                masses[200*y-c] += prob/total
    high = max(loads[:-1])
    require(arm=="free" or 4*high<=total+3,"cap")
    tail = worst(masses)
    avg = (wins-calls/200)/total
    require(avg==sum(r*m for r,m in masses.items())/200,"first moment")
    retries = total-loads[-1]
    J = avg+tail/4-F(total+retries,total*100)
    return dict(J=J,mean=avg,worst=tail,retries=retries,max_load=high,loads=loads,
                wins=wins,calls=calls)


def evaluate(root):
    lock = json.loads((HERE/"capacity_lock.json").read_bytes())
    results,ceilings = {},{}
    _,panels = validate(root)
    for key,_,_,p,idx in transfers(panels):
        groups = grouped(p,idx)
        d = demand(p,idx)
        frozen = lock[key]
        require([[i,b,d[i,b]] for i,b in groups]==frozen["groups"],"known sizes")
        proxy = Problem(p,idx,d,prior=0)
        upper = proxy.fit()
        ceilings[key] = dict(scale=proxy.scale,**upper)
        tables = {arm:frozen[arm]["flow"] for arm in ARMS}
        tables["stop"] = [[(STOP,size)] for size in d.values()]
        tables["upper"] = upper["flow"]
        scores = {a:metric(p,groups,x,a) for a,x in tables.items()}
        cap = scores["upper"]["J"]
        require(cap==F(upper["estimate"]),"oracle replay")
        for arm,a in scores.items():
            if arm!="free":
                a["gap"] = cap-a["J"]
                require(a["gap"]>=0,"restricted optimum")
            if arm not in ("upper","stop"):
                a["fit"] = F(frozen[arm]["estimate"])
        results[key] = dict(failures=sum(d.values()),scores=scores,
                            passed={a:scores["risk"]["J"]>scores[a]["J"] for a in CONTROLS})
    return results,ceilings


if __name__=="__main__":
    s,u = evaluate(sys.argv[1])
    if len(sys.argv)==3 and sys.argv[2]=="upper":
        print(json.dumps(u,sort_keys=True,separators=(",",":")))
    else:
        print(json.dumps(s,sort_keys=True,indent=2,default=str))
