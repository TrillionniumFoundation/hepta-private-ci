"""Compute the exact synthetic test via aggregation of prefixes with the same outstanding order."""
from collections import defaultdict
from itertools import product
import json
from pathlib import Path
from sense_prepare import HERE,check,digest

EDGES = list(product([0,1],[0,1],[-1088,0,960]))


def counts(start,safe):
    # Distribution at a decision before release of the last gain. Values carry multiplicity
    # and cumulative failed solvency tests (even a zero requirement can fail on negative cash).
    table = {(start,0,0,False):(1,0)}
    low = start
    for _ in range(7):
        new = defaultdict(lambda:[0,0])
        for (settled,held,waiting,breach),(ways,veto) in table.items():
            available = settled-held if safe else settled
            for b,u,g in EDGES:
                need = 1088 if u>b else 960 if u<b else 0
                failed = need>available
                action = b if failed else u
                margin = settled+waiting
                earned = g*(action-b)
                value = margin+earned
                low = min(low,value)
                item = new[margin,0 if failed else need,earned,breach or value<0]
                item[0] += ways
                item[1] += veto+ways*failed
        table = new
    lines = [(a+x,broken,n,r) for (a,_,x,broken),(n,r) in table.items()]
    trials = sum(n for _,_,n,_ in lines)
    check(trials==12**7 and (not safe or low>=0),"risk accounting")
    return dict(paths=trials,minimum=low,rejections=sum(r for _,_,_,r in lines),
                below_floor=sum(n for _,fail,n,_ in lines if fail),
                sum_final=sum(k*n for k,_,n,_ in lines),sum_squared=sum(k*k*n for k,_,n,_ in lines))


def run():
    report = [dict(budget=v,safe=counts(v,True),unreserved=counts(v,False)) for v in (0,960,1088,2048,4096)]
    return dict(code=digest(Path(__file__)),device=digest(HERE/"station_device.py"),
                result=dict(depth=7,per_budget=12**7,budgets=report))


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
