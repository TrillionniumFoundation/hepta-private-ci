"""Certify the declared-hazard endpoints by a discounted transient chain."""
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from math import comb
import json
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

from ..student_teacher_crossvalue.review import transitions,check

HERE=Path(__file__).parent
PREV=HERE.parent/"student_teacher_crossvalue"


@lru_cache(None)
def visits(m,keep,periods):
    weights=Counter({(0,0):F(1)})
    entries=Counter()
    if periods is not None:
        for _ in range(periods):
            later=Counter()
            for pair,w in weights.items():
                entries[pair]+=w
                for next_pair,p in transitions(m,*pair).items():
                    later[next_pair]+=keep*w*p
            weights=later
    else:
        for j in range(m+1):
            for c in range(3):
                step=transitions(m,j,c)
                mass=weights[j,c]/(1-keep*step[j,c])
                entries[j,c]=mass
                for key,p in step.items():
                    if key!=(j,c):
                        weights[key]+=keep*mass*p
    return tuple(comb(3,m)*entries[m,i] for i in range(3))


def forecast(history,row,keep,early,h):
    low=high=0
    for m in range(3):
        clear,weak,more=visits(m,keep,h)
        exact=F(history[m])*clear+F(row[m])*weak
        low+=exact
        high+=exact+F(row[m])*more
    return (low*keep,high*keep) if early else (low,high)


def verify(initial,record,refine,early,budget,grid):
    def loss(index,p,t):
        a=initial[str(index)]["stages"]["balanced"]
        b=refine[str(index)]["balanced"]["weak"]
        return forecast(a,b,1-p,early,t)
    def gap(h,t=None):
        low,high=loss(0,h,t)
        a,b=loss(budget,h,t)
        cost=F(2*budget,25)
        return max(F(0),low-b)-cost,high-a-cost
    boundary=record["threshold"]
    if boundary=="always":
        check(gap(F(1))[0]>0)
    elif boundary=="never":
        check(gap(F(0))[1]<=0)
    else:
        n,m=boundary["profit_at"],boundary["nonpositive_at"]
        check(0<=n<m<=grid)
        check(gap(F(n,grid))[0]>0 and gap(F(n+1,grid))[0]<=0)
        check(gap(F(m-1,grid))[1]>0 and gap(F(m,grid))[1]<=0)
    for risk,details in record["risk"].items():
        rate=F(risk)
        low,high=gap(rate)
        check(details["sign"]==int(low>0)-int(high<=0))
        check(low*1000000//1==details["worst_grid_net"])
        check(-((-high)*1000000//1)==details["best_grid_net"])
        for j,name in enumerate(("first_guaranteed","first_possible")):
            first=next((t for t in range(1,65) if gap(rate,t)[j]>0),None) if high>0 else None
            check(details[name]==first)


def run():
    tick=process_time_ns(),perf_counter_ns()
    raw=(HERE/"reset.json").read_bytes()
    data=json.loads(raw)
    old=json.loads((PREV/"results.json").read_bytes())
    tight=(PREV/"refined.json").read_bytes()
    check(sha256(tight).hexdigest()==data["tight_source"])
    later=json.loads(tight)
    checked=0
    for mode,schemes in data["panels"].items():
        for when,budgets in schemes.items():
            for k,record in budgets.items():
                verify(old["panels"][mode],record,later["panels"][mode]["results"],
                       when=="before",int(k),data["grid"])
                checked+=len(record["risk"])
    return dict(source=sha256(raw).hexdigest(),profiles=checked,thresholds=checked//6),dict(
               total=[process_time_ns()-tick[0],perf_counter_ns()-tick[1]])


if __name__=="__main__":
    check(len(sys.argv)==2)
    answer,times=run()
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(times,sort_keys=True,indent=2),file=f)
    print(json.dumps(answer,sort_keys=True,indent=2))
