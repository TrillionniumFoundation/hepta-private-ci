"""Use the same unmodified GEPA loop and realized evidence for both decision rules."""
import contextlib
import io
import json
from pathlib import Path
import sys
from time import perf_counter_ns as now

from deferred_check import wire
from fremont_rank_score import Kernel,NAMES,PIN,START,allocate,enumerate_deletions,fit,robust
from fremont_reference import YEARS,amount,direct
from retention_search import IMAGE,engine
from scale_audit import check
from settle_split_check import digest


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
        check(all(type(v)==int and 0<=v<=3000020 for v in raw))
        ordered = [x for i,x in sorted(zip(batch,raw,strict=True))]
        check(self.seen.setdefault((name,n),ordered)==ordered)
        self.trace.append([name,list(batch),raw])
        return self.module.EvaluationBatch(outputs=raw,scores=[1-x/2**22 for x in raw],
                     trajectories=list(zip(batch,raw,strict=True)) if capture_traces else None)

    def make_reflective_dataset(self,candidate,eval_batch,components_to_update):
        check(components_to_update==["memory"] and len(eval_batch.trajectories)==6)
        return {"memory":[{"weekend":i%2,"loss":v} for i,v in eval_batch.trajectories]}

    def propose_new_texts(self,candidate,reflective_dataset,components_to_update):
        parent = candidate["memory"]
        sample = reflective_dataset["memory"]
        t = [sum(x["loss"] for x in sample if x["weekend"]==w) for w in (0,1)]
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
        check(all(type(v)==int and 0<=v<=3000020 for v in values))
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


def optimize(module,year,start,measure,kernel):
    a = Adapter(module,start,measure)
    t = now()
    with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
        r = module.optimize(seed_candidate={"memory":start},trainset=list(range(6)),valset=list(range(6,10)),
                            adapter=a,reflection_minibatch_size=6,skip_perfect_score=False,
                            stop_callbacks=lambda state:len(a.moves)>=5,max_metric_calls=84,
                            display_progress_bar=False,track_best_outputs=False,seed=year)
    t1 = now()
    order,panel = recover(start,a.trace,a.moves)
    check([x["memory"] for x in r.candidates]==order)
    calls = sum(len(v[1]) for v in a.trace)
    check(calls==r.total_metric_calls==60+4*len(order))
    t2 = now()
    gepa = min(order,key=lambda name:sum(panel[name][6:]))
    t3 = now()
    check(gepa==r.best_candidate["memory"])
    t4 = now()
    picks,values = robust(order,panel,kernel)
    t5 = now()
    trials = enumerate_deletions(panel,values,start)
    main = dict(start=start,year=year,gepa=gepa,choices=picks,accepted=order,values=values,
                moves=a.moves,calls=calls,transcript=a.trace,hash=digest(wire(a.trace)),subsets=trials)
    times = dict(search_ns=t1-t,validation_argmin_ns=t3-t2,all_four_k_ns=t5-t4)
    return main,times


def year_inputs(root,year):
    a,b = [direct(root,year,part)[1] for part in "AB"]
    check([len(g) for g in a]==[3]*8 and [len(g) for g in b]==[5]*8)
    pre = fit(a)
    post = fit([u+v for u,v in zip(a,b,strict=True)])
    tasks = [[(g,b[g][j]) for g in range(w*4,w*4+4)] for j in range(5) for w in range(2)]
    return pre,post,tasks


def search(folder,gepa,native):
    desired = {str(y)+p+".csv" for y in YEARS for p in "AB"}
    check(not folder.is_symlink() and {p.name for p in folder.iterdir()}==desired and
          all(p.is_file() and not p.is_symlink() for p in folder.iterdir()))
    module = engine(gepa)
    kernel = Kernel(native)
    try:
        book,clocks = {},{}
        for year in YEARS:
            pre,post,tasks = year_inputs(folder,year)
            def measure(name,i):
                group = tasks[i]
                requests = [(g,s,x) for g,(s,x,_) in group]
                action, = allocate(name,requests,1,pre,kernel)
                return 20+sum(amount(t) for j,(_,t) in enumerate(group) if j!=action)
            rows,clocks[year] = {},{}
            for start in START:
                rows[start],clocks[year][start] = optimize(module,year,start,measure,kernel)
            book[year] = dict(A=digest(wire(pre)),AB=digest(wire(post)),
                              inputs=digest(wire(tasks)),search=rows)
        return dict(gepa=IMAGE,native=PIN,years=book,operations=kernel.calls),clocks
    finally:
        kernel.close()


def test(gepa,native):
    module = engine(gepa)
    kernel = Kernel(native)
    reports = []
    try:
        for seed in range(10):
            def loss(name,i):
                j = NAMES.index(name)
                if seed==0:
                    return 0
                if seed==1:
                    return 3000020
                if seed==2:
                    return (5-j)*1000 if i<6 else j*1000
                return ((j+seed+1)*85993*(i+3)+i**2)%3000021
            for start in START:
                record,_ = optimize(module,2013+seed,start,loss,kernel)
                if seed in (0,1):
                    check(record["calls"]==64 and record["choices"]==[start]*4)
                reports.append(record)
        return dict(gepa=IMAGE,native=PIN,trials=len(reports),calls=sum(r["calls"] for r in reports),
                    trace=digest(wire(reports)),subsets=sum(r["subsets"] for r in reports))
    finally:
        kernel.close()


if __name__=="__main__":
    directory,binary,*args = map(Path,sys.argv[1:])
    if not args:
        print(json.dumps(test(directory,binary),sort_keys=True,indent=2))
    else:
        source,timing = args
        result,times = search(source,directory,binary)
        with timing.open("xb") as f:
            f.write(wire(times))
        sys.stdout.buffer.write(wire(result))
