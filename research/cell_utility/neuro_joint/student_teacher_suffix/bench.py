"""Exact independent suffix edits on twenty deletions, measured against complete group replies."""
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns,process_time_ns

from prefix import encoded
from ..student_teacher_withdraw import bench as base
from . import delta as d

q,m,check = d.q,d.m,base.check
HERE = Path(__file__).parent
ARMS = ("full",*d.MODES)
REPEATS = 3
FILES = ("PLAN.md","bench.py","delta.py","test_delta.py","../student_teacher_equivalence/classes.py",
         "../student_teacher_equivalence/results.json","../student_teacher_withdraw/bench.py",
         "../student_teacher_withdraw/cell.py","../student_teacher_withdraw/results.json",
         "../student_teacher_calibrated/router.py","../student_teacher_calibrated/train.py",
         "../student_batches/selector.py","../student_trigger/router.py")


class Clock:
    def __init__(self):
        self.wall = defaultdict(lambda:[0]*REPEATS)
        self.cpu = defaultdict(lambda:[0]*REPEATS)

    def invoke(self,k,j,f,*args,**kwargs):
        wall,cpu = perf_counter_ns(),process_time_ns()
        value = f(*args,**kwargs)
        self.cpu[k][j] += process_time_ns()-cpu
        self.wall[k][j] += perf_counter_ns()-wall
        return value

    def report(self):
        return {k:dict(wall_ms=[round(x/1e6,4) for x in self.wall[k]],
                       cpu_ms=[round(x/1e6,4) for x in self.cpu[k]],
                       wall_median_ms=round(median(self.wall[k])/1e6,4),
                       cpu_median_ms=round(median(self.cpu[k])/1e6,4)) for k in self.wall}


def rotate(names,j):
    k = j%len(names)
    return names[k:]+names[:k]


def send_full(device,ticket,header,request):
    # Same version fields and group encoding as incremental updates.
    tx = encoded([header,request])
    whole = tuple((k,tuple(a)) for k,a in d.unwrap(tx,header))
    reply = device.answer(ticket,whole)
    rx = encoded([header,d.correction({},reply)])
    return d.apply({},rx,header),Counter(request_bytes=len(tx),reply_bytes=len(rx),contacts=1)


def send_patch(cache,branch,target):
    h = cache.header(branch)
    tx = d.message(h,cache.baseline,target)
    rx,counts = cache.run(tx,branch)
    result = d.apply(cache.reply,rx,h)
    counts.update(dict(request_bytes=len(tx),reply_bytes=len(rx),contacts=1))
    return result,counts


def prepare(devices,baseline,common):
    timer = Clock()
    caches = {}
    sizes = defaultdict(Counter)
    for i,(device,ticket) in devices.items():
        for j in range(REPEATS):
            for name in rotate(d.MODES,i+2*j):
                cache = timer.invoke(name,j,d.Cache,device,ticket,baseline[i],common,name,approved=True)
                if j==REPEATS-1:
                    caches[i,name] = cache
                    sizes[name].update(dict(bytes=cache.size(),rows_for_index=cache.visited,
                            checkpoints=len(cache.checkpoints),history_steps=cache.visited if cache.stride else 0))
                else:
                    cache.close()
    return caches,sizes,timer.report()


def run(repo):
    common,_ = q.universal()
    devices,packets,_,cold,_ = base.collect(repo)
    prior = base.new_bank(packets)
    initial,_ = m.assemble(prior,devices,{})
    cold.compare(prior,initial)
    sizes = {i:sum(1 for _ in q.rows(dev)) for i,(dev,_) in devices.items()}
    caches,construction,setup = prepare(devices,initial,common)
    timer = Clock()
    totals = defaultdict(Counter)
    for branch in sorted(devices):
        active = {i:pair for i,pair in devices.items() if i!=branch}
        current = base.new_bank(packets)
        current.withdraw([key for key in packets if key[0]==branch])
        target,traffic = m.assemble(current,active,{})
        _,exact = cold.compare(current,target)
        totals["reference"].update(dict(contacts=traffic["contacts"],
            bytes=traffic["requests"]+traffic["replies"],rows=sum(sizes[i] for i in active)))
        answers = defaultdict(dict)
        for i,(device,ticket) in active.items():
            req,truth,_ = target[i]
            expected = encoded(d.pack(truth))
            canonical = q.index(req,common)
            original = caches[i,"scan"]
            if canonical==original.baseline:
                check(encoded(d.pack(initial[i][1]))==expected)
                for name in ARMS:
                    answers[name][i] = initial[i][1]
                    totals[name]["unchanged_devices"] += 1
                continue
            for j in range(REPEATS):
                for name in rotate(ARMS,branch+i+3*j):
                    if name=="full":
                        answer,stats = timer.invoke(name,j,send_full,device,ticket,
                                                     original.header(branch),canonical)
                        stats["replayed"] = sizes[i]
                    else:
                        answer,stats = timer.invoke(name,j,send_patch,caches[i,name],branch,canonical)
                    matches = encoded(d.pack(answer))==expected
                    check(matches or name=="stale")
                    if j==0:
                        answers[name][i] = answer
                        totals[name].update(stats)
                        totals[name]["wrong_groups"] += int(not matches)
                    else:
                        check(answer==answers[name][i])
        for name in ARMS:
            check(set(answers[name])==set(active))
            match = encoded(m.combine(answers[name]))==encoded(exact)
            check(match or name=="stale")
            totals[name]["wrong_fit"] += int(not match)
        print(f"verified {totals['reference']['contacts']//19} scenarios",file=sys.stderr,flush=True)
    former = json.loads((HERE/"../student_teacher_equivalence/results.json").read_bytes())["protocols"]
    check(totals["reference"]["bytes"]==former["all"]["bytes"])
    check(totals["full"]["replayed"]==former["universal"]["rows_recomputed"])
    for name in ARMS:
        stats = totals[name]
        stats["computed_terms"] = stats["replayed"]*(1 if name=="full" else 2)
        stats["bytes"] = stats["request_bytes"]+stats["reply_bytes"]
        check(stats["contacts"]==former["universal"]["contacts"] and
              stats["contacts"]+stats["unchanged_devices"]==380)
        if name not in ("full","stale"):
            check(stats["bytes"]==totals["scan"]["bytes"])
    for cache in caches.values():
        cache.close()
        check(not cache.reply and not cache.baseline and not cache.checkpoints and not cache.index)
    for dev,ticket in devices.values():
        dev.revoke(ticket)
    check(all(not dev.local and not dev.seen for dev,_ in devices.values()))
    prior.withdraw(list(packets))
    check(not prior.active and not prior.values)
    report = dict(accounts=len(devices),fold_sets=len(cold.memo),cache=construction,
                  scores=totals,cleared=True,repeats=REPEATS,
                  files={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})
    cost = dict(setup=setup,refresh=timer.report())
    return report,cost


if __name__=="__main__":
    results,costs = run(Path(sys.argv[1]))
    if len(sys.argv)>2:
        with open(sys.argv[2],"x") as out:
            print(json.dumps(costs,sort_keys=True,indent=2),file=out)
    print(json.dumps(results,sort_keys=True,indent=2))
