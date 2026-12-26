"""Bounded risk preference and a prequential choice of the next modifier."""
import json
import os
from pathlib import Path
import sys

from meter_source import check
from quarter_bare import mapped

LOCK = "9395ae21b466c14e7a0cf3310e5874824479882d3253c637a29b07faae902159"
ARMS = ("D","R",*(f"M{i}" for i in range(6)))
POINT = 10**6
BAD = 2**64-1


def check_native(folder):
    handles = []
    calls = 0
    try:
        score = mapped(folder,LOCK,"london",handles)["london_cost"]
        for k in range(5):
            peaks = sorted({0,k,2000000*k,*range(0,1000000*k+1,65537)})
            for w in peaks:
                for s in sorted({w,w*10,w*4,w+(w//3)}):
                    for u in range(17):
                        for c in range(2):
                            value = (16-u)*s+10*u*w+16000*k*c
                            check(score(k,s,w,u,c)==value,"rank")
                            calls += 1
        errors = [(5,0,0,0,0),(0,1,1,0,0),(1,9,10,0,0),(1,11,1,0,0),
                  (1,1,1,17,0),(1,1,1,0,2),(4,8000001,8000001,0,1)]
        for i in range(5):
            row = [1]*5
            row[i] = BAD
            errors.append(row)
        for row in errors:
            check(score(*row)==BAD,"invalid")
        return dict(checked=calls,rejected=len(errors),native=LOCK)
    finally:
        while handles:
            os.close(handles.pop())


def choose(history,origin,u,fn):
    n = len(history)
    check(origin in ARMS and 0<=u<=16 and n<=4,"state")
    costs = []
    for i,arm in enumerate(ARMS):
        batches = [[(group[arm]["loss"]-group["D"]["loss"])//185 for group in h["groups"]]
                   for h in history]
        check(all(len(b)==10 for b in batches),"groups")
        s = sum(map(sum,batches))
        w = sum(map(max,batches))
        moved = int(arm!=origin)
        observed = fn(n,s+10*n*POINT,w+n*POINT,u,moved)
        adjusted = observed-160*n*POINT
        check(observed!=BAD and adjusted==(16-u)*s+10*u*w+16000*n*moved,"native value")
        costs.append((adjusted,moved,i))
    return ARMS[min(costs)[-1]]


def prior_loss(history,u,fn):
    return sum(row["total"][choose(history[:j],initial,u,fn)]["loss"]
               for j,row in enumerate(history) for initial in ("D","M0"))


def plan(history,fn):
    u = 0
    incumbent = control = "M0"
    # Replay only data already settled at the beginning of this wave.
    for i in range(len(history)+1):
        past = history[:i]
        heirs = sorted({u,max(0,u-4),min(16,u+4)})
        costs = {str(j):prior_loss(past,j,fn) for j in heirs}
        after = min(heirs,key=lambda j:(costs[str(j)],int(j!=u),j))
        votes = {arm:[choose(past,arm,model,fn) for model in (u,after)]
                 for arm in ("D","M0",incumbent)}
        candidate = votes[incumbent][1]
        fixed = choose(past,control,0,fn)
        follow = min(ARMS,key=lambda a:sum(r["total"][a]["loss"] for r in past)) if past else "M0"
        if i==len(history):
            return dict(wave=i,origin=incumbent,before=u,after=after,empirical=costs,
                        votes=votes,live=candidate,fixed=fixed,follow=follow,
                        varied=any(a!=b for a,b in votes.values()))
        u,incumbent,control = after,candidate,fixed
    raise ValueError("state")


if __name__=="__main__":
    print(json.dumps(check_native(Path(sys.argv[1])),indent=2,sort_keys=True))
