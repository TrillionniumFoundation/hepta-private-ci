"""Differential tests for quantization, tie breaking and two-start succession, using no Seattle observations."""
from copy import deepcopy
from itertools import product
import json
from pathlib import Path
import sys

from deferred_check import wire
from fremont_rank_daily import confirm,daily,objective,schedule
from fremont_rank_review import sufficient
from fremont_rank_score import Kernel,NAMES,fit
from fremont_rank_stage import advance
from scale_audit import check
from settle_split_check import digest


def choices():
    count = 0
    for left,right,old in product(range(16),range(16),range(4)):
        table = {s:[[8,30-((code>>k)&1),6] for k in range(4)] for s,code in [("X",left),("L1",right)]}
        expected = []
        for k in (old-1,old+1):
            if 0<=k<=3 and ((left&right)>>k)&1 and not (((left|right)>>old)&1):
                expected.append(k)
        check(advance(old,table)==(expected[0] if expected else old,expected))
        count += 1
    pair = dict(X=[[6,8,2],[6,9,2],[6,8,2],[6,0,2]],L1=[[6,7,2],[5,9,2],[7,7,2],[5,0,2]])
    check(advance(1,pair)==(2,[0,2]))
    pair["L1"][2][0] = 4
    check(advance(1,pair)==(0,[0]))
    pair["L1"][0][1] = 9
    check(advance(1,pair)==(1,[]))
    return count+3


def examples(data,k):
    model = fit(data)
    ref = sufficient(data)
    sample = [[] for _ in range(8)]
    for day in range(1,25):
        for h in range(day):
            position = (day%2)*4+h//6
            stamp = f"2020-10-{day:02}T{h:02}"
            sample[position].append((stamp,0 if day%4==0 else h**2,day*31))
    public,truth = schedule(sample)
    picks,_ = daily(model,public,k)
    book = {}
    for name in NAMES:
        row = objective(picks[name],truth)
        check(row==confirm(name,ref,sample,picks[name]))
        before = deepcopy(picks[name])
        if name=="X":
            last = [s for s in before if s.startswith("2020-10-24")]
            check([int(s[-2:]) for s in last]==list(range(6)))
        fixed = {s:10**6-d for s,d in truth.items()}
        check(objective(before,fixed)!=row and before==picks[name])
        book[name] = [digest(wire(before)),row]
    return book


if __name__=="__main__":
    kernel = Kernel(Path(sys.argv[1]))
    try:
        logs = [examples([[("t",u+(j+2)*i,v+i) for j in range(8)] for i in range(8)],kernel)
                for u,v in [(0,0),(400,600),(0,999900),(999900,21)]]
        print(json.dumps(dict(inheritance=choices(),sets=len(logs),rank=kernel.calls,
                              record=digest(wire(logs))),sort_keys=True,indent=2))
    finally:
        kernel.close()
