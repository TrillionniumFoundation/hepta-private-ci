"""Two real GEPA searches and a separate, complete, deterministic evaluation."""
from collections import Counter
import contextlib
import io
from itertools import product
import json
import os
from pathlib import Path
import sys
import time

from meter_source import check,identity
from quarter_bare import mapped
from retention_bound import LOCK,reference
from retention_search import ORDER,Replay,engine

LEVELS = tuple(range(5))


def run_engine(gepa,measure,g,initial):
    adapter = Replay(gepa,measure)
    adapter.visited = {initial}
    capture = io.StringIO()
    with contextlib.redirect_stdout(capture),contextlib.redirect_stderr(capture):
        r = gepa.optimize(seed_candidate={"memory":initial},trainset=list(range(74)),
                          valset=list(range(74,111)),adapter=adapter,reflection_minibatch_size=74,
                          skip_perfect_score=False,stop_callbacks=lambda state:len(adapter.proposals)>=5,
                          max_metric_calls=962,display_progress_bar=False,track_best_outputs=False,
                          seed=71+g)
    active = [initial]
    tape = iter(adapter.evaluated)
    def confirm(k,n):
        total = sum(adapter.seen[k,n==74])
        check(next(tape,None)==[k,n,total],"metric calls")
        return total
    confirm(initial,37)
    for p,q in adapter.proposals:
        check(p in active,"parent eligibility")
        left = confirm(p,74)
        right = confirm(q,74)
        if right<left:
            active.append(q)
            confirm(q,37)
        else:
            check((q,False) not in adapter.seen,"no validation")
    check(active==[a["memory"] for a in r.candidates] and next(tape,None) is None,"frontier")
    check(set(ORDER)==adapter.visited and r.total_metric_calls==740+37*len(active),"budget")
    selection = min(active,key=lambda name:sum(adapter.seen[name,False]))
    check(selection==r.best_candidate["memory"],"winner")
    return dict(start=initial,winner=selection,calls=r.total_metric_calls,accepted=active,
                parents=adapter.proposals,log=adapter.evaluated,digest=adapter.records.hexdigest())


def robust(row,anchor,kernel):
    def omit(skip,level):
        def week_sum(v):
            return [sum(v[37*w+i] for w in range(3) if w!=skip) for i in range(37)]
        return reference(week_sum(row),week_sum(anchor),level,kernel)
    return omit(-1,0),max(omit(skip,1) for skip in range(3))


def select(costs,base,u):
    values = {n:2*(4-u)*t+3*u*m for n,(t,m) in costs.items()}
    name = min(ORDER,key=lambda n:(values[n],n!=base))
    check(name==base or values[name]<0,"strict tie")
    return name


def decide(gepa,measure,g,kernel,times):
    experiments = {}
    for key,base in (("G","old"),("S","slow")):
        start = time.process_time_ns()
        experiments[key] = run_engine(gepa,measure,g,base)
        times[key] += time.process_time_ns()-start
    start = time.process_time_ns()
    panel = {name:[measure(name,i) for i in range(111)] for name in ORDER}
    times["all"] += time.process_time_ns()-start
    start = time.process_time_ns()
    def lowest(names):
        return min((k for k in ORDER if k in names),key=lambda n:sum(panel[n]))
    raw = lowest(ORDER)
    costs = {p:{s:robust(row,panel[p],kernel) for s,row in panel.items()} for p in ("old","slow")}
    choices = {p:[select(t,p,u) for u in LEVELS] for p,t in costs.items()}
    times["choose"] += time.process_time_ns()-start
    for info in experiments.values():
        for name,n,value in info["log"]:
            check(value==sum(panel[name][:74] if n==74 else panel[name][74:]),"different loss")
    # A0 uses only arms already fully observed by G.
    original = lowest(experiments["G"]["accepted"])
    return dict(G=experiments["G"],S=experiments["S"],P=raw,A0=original,
                panel=identity(panel),costs=costs,choices=choices)


def dispatch(s,u):
    return {"G":s["G"]["winner"],"S":s["S"]["winner"],"A0":s["A0"],"P":s["P"],
            "D":s["choices"]["old"][2],"H":s["choices"]["slow"][2],
            "strict":s["choices"]["slow"][4],"inherited":s["choices"]["slow"][u]}


def test(directory,folder):
    fd = []
    records = []
    try:
        fn = mapped(directory,LOCK,"retention",fd)["retention_score"]
        gepa = engine(folder)
        for i in range(5):
            def label(name,index):
                pos = ORDER.index(name)
                if i==0:
                    return 0
                if i==1:
                    return 1000000
                return ((index+7)*(pos+1)*i*119)%1000001
            seen = Counter()
            def measure(name,index):
                seen[name,index] += 1
                return label(name,index)
            r = decide(gepa,measure,i,fn,Counter())
            check(sum(seen.values())==r["G"]["calls"]+r["S"]["calls"]+666,"all calls")
            check(len(seen)==666,"all pairs")
            if i<=1:
                check(dispatch(r,2)["H"]=="slow" and dispatch(r,2)["D"]=="old","tie")
            records.append(identity(r))
        # Compare both extrema against literal deletion of a week and at most one household.
        trials = 0
        for values in product((-10**6,-1,0,1,10**6),repeat=6):
            series = [values[2*w+h] if h<2 else 0 for w in range(3) for h in range(37)]
            x = [max(v,0) for v in series]
            y = [max(-v,0) for v in series]
            # Other households contribute zero, so case 2 also covers no removal.
            exact = max(sum(values[2*w+h] for w in range(3) for h in range(2)
                            if w!=t and h!=j) for t in range(3) for j in range(3))
            check(robust(x,y,fn)==(sum(values),exact),"week deletion")
            trials += 1
    finally:
        while fd:
            os.close(fd.pop())
    return dict(dual=records,tests=trials)


if __name__=="__main__":
    print(json.dumps(test(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True,indent=2))
