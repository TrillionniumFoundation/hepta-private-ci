"""Independent value-table and integer-envelope audit of the synthetic accounting."""
from collections import Counter
from fractions import Fraction as Q
from functools import lru_cache
from hashlib import sha256
import json
from math import lcm
from pathlib import Path
import sys
from time import process_time_ns,perf_counter_ns

from ..student_teacher_crosscoalition import score as replay

a = replay.a
fit = a.fit
HERE = Path(__file__).parent
check = fit.check


def marginals(values,i):
    j,k = [2**n for n in range(3) if n!=i]
    r = 2**i
    den = 2*lcm(*(v.denominator for v in values))
    w = [int(v*den) for v in values]
    p = w[r]
    q = (w[r+j]-w[j]+w[r+k]-w[k])//2
    s = w[7]-w[7-r]
    origin = Q(p+q+s,3*den)
    A = 2*p-q-s
    B = 2*p+2*q-4*s
    def excess(c):
        return Q(A*c+B,3*den*(c+1)*(c+2))
    if A>0:
        lo,hi = 2,3
        while excess(hi+1)>excess(hi):
            hi *= 2
        while lo<hi:
            mid = (lo+hi)//2
            if excess(mid)>=excess(mid+1):
                hi = mid
            else:
                lo = mid+1
        charge = excess(lo)
    else:
        charge = max(Q(0),excess(2))
    if charge==0:
        check(A<=0 and 2*A+B<=0)
    else:
        # All-integer tightness of the debit. The minimum residual must be zero.
        m,n = charge.numerator,charge.denominator
        vertex = (n*A-9*m*den)//(6*m*den)
        def remainder(c):
            return 3*den*m*(c+1)*(c+2)-n*(A*c+B)
        check(min(remainder(max(2,c)) for c in (vertex,vertex+1))==0)
    curve = [origin+(c-1)*excess(c) for c in range(1,33)]
    return dict(original=origin,limit=Q(p,den),debit=charge,curve=curve)


def amounts(rows,axis):
    transformed = [[marginals(rows[key],i) for i in range(3)] for key in sorted(rows)]
    result = dict(size=len(rows),signature=replay.signature(transformed))
    mean = replay.flatten(list(rows.values()))
    for i,key in enumerate(replay.NODES[axis]):
        records = [a[i] for a in transformed]
        overall = marginals(mean,i)
        group = dict(original=overall["original"],same_after_merge=len(rows),
                     tasks_nonincrease=sum(not r["debit"] for r in records),
                     mean_nonincrease=not overall["debit"],mean_debit=overall["debit"],
                     per_task_debit=max(r["debit"] for r in records))
        for tag,j in (("limit",-1),("two",1),("thirty_two",31)):
            old = [r["original"] for r in records]
            new = [r["limit"] if j<0 else r["curve"][j] for r in records]
            diff = [x-y for x,y in zip(new,old,strict=True)]
            group[tag] = [sum(new)/len(rows),sum(diff)/len(rows),
                          sum(v>0 for v in diff),sum(v==0 for v in diff),sum(v<0 for v in diff)]
        result[key] = group
    return result


def device(packets):
    items = []
    for group,ids in fit.orders(True):
        if group=="ART/three":
            cases = [[(x,y==2) for x,y in fit.decode(packets[k])] for k in ids]
            items.append((ids,cases))
    machine = a.compile_tables(items)
    @lru_cache(None)
    def forecast(history,prefix):
        keys = fit.fit.old.identifiers(a.SimpleNamespace(history=history,roles=prefix))
        return tuple(a.predict(keys,v) for v in machine)
    return forecast


def run(repo):
    start = process_time_ns(),perf_counter_ns()
    raw = (HERE/"results.json").read_bytes()
    report = json.loads(raw)
    original = (replay.HERE/"results.json").read_bytes()
    check(sha256(original).hexdigest()==report["source"])
    controls = json.loads(original)["results"]
    common = fit.historical(repo)
    _,_,split = fit.split.run(repo)
    revised = {}
    totals = Counter()
    pool = {}
    for fold,(allowed,validation) in split.items():
        proposals,scope = fit.lessons(repo,allowed)
        for mode,local in proposals.items():
            pool[mode,fold] = device({**common,**local})
    for teacher in fit.task.src.TEACHERS:
        tasks,_ = fit.task.src.read(repo,teacher)
        for mode in fit.MODES:
            table = revised.setdefault(mode,{})
            table[teacher] = {ax:{} for ax in a.AXES}
            joined = {ax:{} for ax in a.AXES}
            for fold,(_,validation) in split.items():
                events = {}
                for key in validation:
                    sequence = []
                    for trial,history in tasks[key].items():
                        tape = fit.task.adapt(history,mode=="service_lookup",Counter())
                        sequence.extend(fit.task.src.stream(tape,"lookup",pool[mode,fold],Counter()))
                    events[key] = sequence
                for idx,axis in enumerate(a.AXES):
                    rows = {k:replay.one(v,idx) for k,v in events.items()}
                    base = controls[mode]["studies"][teacher][axis][fold]
                    check(replay.summarize(rows,axis)["proof"]==base["proof"])
                    scores = {key:value for key,(value,_) in rows.items()}
                    joined[axis].update(scores)
                    result = amounts(scores,axis)
                    table[teacher][axis][fold] = result
                    for participant in replay.NODES[axis]:
                        item = result[participant]
                        totals[mode,"groups"]+=1
                        totals[mode,"tasks"]+=len(scores)
                        totals[mode,"failed_mean"]+=int(not item["mean_nonincrease"])
                        totals[mode,"failed_one"]+=int(item["per_task_debit"]>0)
                        totals[mode,"at_two"]+=item["two"][2]
                        totals[mode,"at_any"]+=len(scores)-item["tasks_nonincrease"]
            for axis,data in joined.items():
                table[teacher][axis]["all"] = amounts(data,axis)
        del tasks
    check(report["exact"]==replay.signature(revised) and report["results"]==replay.simplified(revised))
    counts = {mode:{k:n for (m,k),n in totals.items() if m==mode} for mode in fit.MODES}
    return dict(source=sha256(raw).hexdigest(),counts=counts),dict(
            total=[process_time_ns()-start[0],perf_counter_ns()-start[1]])


if __name__=="__main__":
    check(len(sys.argv)==3)
    result,clocks = run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as stream:
        print(json.dumps(clocks,sort_keys=True,indent=2),file=stream)
    print(json.dumps(result,sort_keys=True,indent=2))
