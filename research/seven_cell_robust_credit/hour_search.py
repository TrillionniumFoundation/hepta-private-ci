"""Same optimizer and proposal path for both seeds. B only, at full daily resolution."""
import contextlib
import io
import json
from pathlib import Path
import sys
from time import perf_counter_ns as clock, process_time_ns as cpu

from deferred_check import wire
from fremont_reference import amount,decision,recorded
from hour_develop import FIXED,settle
from hour_numeric import Kernel,PIN,actions,scoring
from hour_source import load,panel,sample,tag,tasks
from retention_search import IMAGE,engine
from scale_audit import check
from settle_split_check import digest

NAMES = ("X","A16","A8","A4","D4","S8")
START = NAMES[:2]
SIZE = 2**32


class Adapter:
    def __init__(self,module,start,measure):
        self.module = module
        self.measure = measure
        self.tried = {start}
        self.moves = []
        self.trace = []
        self.seen = {}

    def evaluate(self,batch,candidate,capture_traces=False):
        name = candidate["memory"]
        check(name in self.tried and list(candidate)==["memory"])
        n = len(batch)
        check(n in (4,6) and sorted(batch)==(list(range(6)) if n==6 else list(range(6,10))))
        raw = [self.measure(name,i) for i in batch]
        check(all(type(v)==int and 0<=v<=3000000000 for v in raw))
        ordered = [x for i,x in sorted(zip(batch,raw,strict=True))]
        check(self.seen.setdefault((name,n),ordered)==ordered)
        self.trace.append([name,list(batch),raw])
        return self.module.EvaluationBatch(outputs=raw,scores=[1-x/SIZE for x in raw],
                     trajectories=list(zip(batch,raw,strict=True)) if capture_traces else None)

    def make_reflective_dataset(self,candidate,eval_batch,components_to_update):
        check(components_to_update==["memory"] and len(eval_batch.trajectories)==6)
        return {"memory":[{"odd":i%2,"loss":v} for i,v in eval_batch.trajectories]}

    def propose_new_texts(self,candidate,reflective_dataset,components_to_update):
        parent = candidate["memory"]
        sample = reflective_dataset["memory"]
        t = [sum(x["loss"] for x in sample if x["odd"]==w) for w in (0,1)]
        step = 1 if t[0]>=t[1] else -1
        for j in range(1,len(NAMES)):
            next_name = NAMES[(NAMES.index(parent)+step*j)%len(NAMES)]
            if next_name not in self.tried:
                self.tried.add(next_name)
                self.moves.append([parent,next_name])
                return {"memory":next_name}
        raise ValueError("proposal budget")


def recover(start,trace,moves):
    """Replay the calls in order without invoking the optimizer or evaluating new questions."""
    rows = iter(trace)
    log = {}
    visited = {start}
    frontier = [start]
    def read(name,n):
        tag,index,values = next(rows)
        check(tag==name and len(index)==n and sorted(index)==list(range(0 if n==6 else 6,
                                                                         6 if n==6 else 10)))
        check(all(type(v)==int and 0<=v<=3000000000 for v in values))
        val = [v for _,v in sorted(zip(index,values,strict=True))]
        check(log.setdefault((tag,n),val)==val)
        return sum(val)
    read(start,4)
    for parent,name in moves:
        check(parent in frontier and name not in visited)
        base = read(parent,6)
        prev = log[parent,6]
        menu = list(NAMES)
        if sum(prev[1::2])>sum(prev[::2]):
            menu.reverse()
        i = menu.index(parent)
        check(name==next(v for v in menu[i:]+menu[:i] if v not in visited))
        visited.add(name)
        if read(name,6)<base:
            frontier.append(name)
            read(name,4)
    check(next(rows,None) is None and visited==set(NAMES))
    panel = {name:log[name,6]+log[name,4] for name in frontier}
    return frontier,panel


def optimize(module,year,start,measure):
    a = Adapter(module,start,measure)
    t,c = clock(),cpu()
    with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
        r = module.optimize(seed_candidate={"memory":start},trainset=list(range(6)),valset=list(range(6,10)),
                            adapter=a,reflection_minibatch_size=6,skip_perfect_score=False,
                            stop_callbacks=lambda state:len(a.moves)>=5,max_metric_calls=84,
                            display_progress_bar=False,track_best_outputs=False,seed=year)
    elapsed = [clock()-t,cpu()-c]
    order,losses = recover(start,a.trace,a.moves)
    check([x["memory"] for x in r.candidates]==order)
    calls = sum(len(v[1]) for v in a.trace)
    check(calls==r.total_metric_calls==60+4*len(order))
    best = min(order,key=lambda name:sum(losses[name][6:]))
    check(best==r.best_candidate["memory"])
    return dict(best=best,accepted=order,moves=a.moves,calls=calls,
                call_order=[[name,ix] for name,ix,_ in a.trace],trace=digest(wire(a.trace))),elapsed


def history(folder,manifest,site,year):
    samples = []
    missing = []
    for part in "AB":
        groups,meta = load(folder,site,year,part)
        check(meta==manifest[tag(site,year,part)])
        samples.append(sample(groups,part))
        if samples[-1] is None:
            missing.append(part)
    visible = sorted((stamp,x) for group in groups for stamp,x,_ in group)
    if len({stamp[:10] for stamp,x in visible})<10:
        missing.append("dates")
    if missing:
        return None,missing
    a,b = samples
    flags = [decision(aa,bb)[0]["selected"] for aa,bb in zip(a,b,strict=True)]
    return (flags,visible,{t[0]:amount(t) for g in groups for t in g}),[]


def divide(days):
    n = len(days)
    check(10<=n<=123)
    return [days[j*n//10:(j+1)*n//10] for j in range(10)]


def evaluate(module,year,inputs,kernel):
    flags,requests,labels = inputs
    t,c = clock(),cpu()
    groups = divide(scoring(requests,tuple(FIXED[k] for k in NAMES[1:]),kernel))
    tasks = []
    for section in groups:
        truth = {s:labels[s] for group in section for s,_ in group}
        daily = [len(group)//4 for group in section]
        tasks.append((section,daily,truth))
    timing = {"features":[clock()-t,cpu()-c]}
    def metric(name,j):
        rows,quota,target = tasks[j]
        pos = actions(rows,quota,lambda keys:keys[NAMES.index(name)])
        score = settle(target,pos)
        return score,digest(wire(pos))
    def measure(name,j):
        return metric(name,j)[0][1]
    record = {}
    for start in START:
        item,timing[start] = optimize(module,year,start,measure)
        item["positions"] = sum(len(tasks[j][2]) for _,idx in item["call_order"] for j in idx)
        item["reads"] = sum(sum(tasks[j][1]) for _,idx in item["call_order"] for j in idx)
        record[start] = item
    # Measured after both decisions for separate audit and fully informed comparators.
    t,c = clock(),cpu()
    table = {name:[metric(name,j) for j in range(10)] for name in NAMES}
    timing["exhaustive"] = [clock()-t,cpu()-c]
    scores = {name:[row[0] for row in items] for name,items in table.items()}
    return dict(flags=flags,batches=scores,check=digest(wire(table)),search=record,
                hours=[len(row[2]) for row in tasks]),timing


def run(source,gepa,native,index):
    check({p.name for p in source.iterdir()}=={tag(*item)+".csv" for item in tasks("AB")})
    manifest = recorded("hour_ab_source.json")
    module = engine(gepa)
    lib = Kernel(native)
    try:
        book,timer = {},{}
        for site,year in panel(index):
            key = tag(site,year,"")
            inputs,missing = history(source,manifest,site,year)
            if missing:
                book[key] = {"missing":missing}
            else:
                book[key],timer[key] = evaluate(module,year,inputs,lib)
        return dict(gepa=IMAGE,hia=PIN,calls=lib.calls,block=index,sites=book),timer
    finally:
        lib.close()


if __name__=="__main__":
    source,gepa,native,block,path = sys.argv[1:]
    result,times = run(Path(source),Path(gepa),Path(native),int(block))
    with Path(path).open("xb") as fd:
        fd.write(wire(times))
    sys.stdout.buffer.write(wire(result))
