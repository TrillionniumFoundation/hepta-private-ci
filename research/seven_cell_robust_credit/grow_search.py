"""Run unmodified GEPA and a two-period selection rule on the same frozen proposals."""
import contextlib
from fractions import Fraction
import io
import json
from pathlib import Path
import sys
from time import perf_counter_ns as wall,process_time_ns as process

from deferred_check import wire
from retention_search import engine,IMAGE
from scale_audit import check
from settle_split_check import digest


class Adapter:
    def __init__(self,module,table,train,val):
        self.module = module
        self.table = table
        self.train = train
        self.val = val
        self.trace = []
        self.moves = []

    def evaluate(self,batch,candidate,capture_traces=False):
        i = int(candidate["growth"])
        check(0<=i<=len(self.moves) and sorted(batch) in [self.train,self.val])
        loss = [self.table[k][i][1] for k in batch]
        check(all(type(u)==int and 0<=u<=3000000000 for u in loss))
        self.trace.append([i,list(batch),loss])
        return self.module.EvaluationBatch(outputs=loss,scores=[1-u/2**32 for u in loss],
             trajectories=list(zip(batch,loss,strict=True)) if capture_traces else None)

    def make_reflective_dataset(self,candidate,eval_batch,components_to_update):
        check(components_to_update==["growth"])
        return {"growth":[{"key":key,"cost":v} for key,v in eval_batch.trajectories]}

    def propose_new_texts(self,candidate,reflective_dataset,components_to_update):
        # Order is determined by B before the outer search can see any C.
        parent = int(candidate["growth"])
        proposal = len(self.moves)+1
        check(proposal<=5 and len(reflective_dataset["growth"])==len(self.train))
        self.moves.append([parent,proposal])
        return {"growth":str(proposal)}


def select(table,train,val,accepted):
    stats = {}
    for idx in accepted:
        def gain(keys):
            return sum(table[k][0][1]-table[k][idx][1] for k in keys)
        ahead = [gain(z) for z in (train,val)]
        wins = sum(table[k][idx][1]<table[k][0][1] for k in train+val)
        hits = sum(table[k][idx][0]-table[k][0][0] for k in train+val)
        ratio = sum(Fraction(table[k][0][1]-table[k][idx][1],max(1,table[k][0][1]))
                    for k in train+val)
        eligible = idx==0 or (min(ahead)>0 and hits>=0 and 2*wins>=len(train+val) and ratio>0)
        stats[idx] = [ahead,hits,wins,str(ratio),eligible]
    choice = max((i for i in accepted if stats[i][-1]),key=lambda i:Fraction(stats[i][3]))
    return choice,stats


def recover(table,train,val,trace,moves):
    log = iter(trace)
    order = [0]
    def consume(i,keys):
        k,seq,loss = next(log)
        check(k==i and sorted(seq)==keys and loss==[table[t][i][1] for t in seq])
        return sum(loss)
    scores = [consume(0,val)]
    for index,(parent,child) in enumerate(moves,1):
        check(parent in order and child==index)
        prev = consume(parent,train)
        if consume(child,train)<prev:
            scores.append(consume(child,val))
            order.append(child)
    check(next(log,None) is None and len(moves)==5)
    return order,order[scores.index(min(scores))]


def decide(module,table,first,second,seed):
    keys = sorted(table)
    check(first and second and set(first).isdisjoint(second) and sorted(first+second)==keys)
    check(all(len(table[k])==6 and len({s[2] for s in table[k]})==1 for k in keys))
    train,val = sorted(first),sorted(second)
    a = Adapter(module,table,train,val)
    t,c = wall(),process()
    with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
        r = module.optimize(seed_candidate={"growth":"0"},trainset=train,valset=val,adapter=a,
                        reflection_minibatch_size=len(train),skip_perfect_score=False,
                        stop_callbacks=lambda state:len(a.moves)>=5,
                        max_metric_calls=10*len(train)+6*len(val),seed=seed,
                        display_progress_bar=False,track_best_outputs=False)
    clock = {"GEPA":[wall()-t,process()-c]}
    accepted,e = recover(table,train,val,a.trace,a.moves)
    check([int(item["growth"]) for item in r.candidates]==accepted and int(r.best_candidate["growth"])==e)
    calls = sum(len(v[1]) for v in a.trace)
    check(calls==r.total_metric_calls==10*len(train)+len(accepted)*len(val))
    t,c = wall(),process()
    h,stats = select(table,train,val,accepted)
    clock["guard"] = [wall()-t,process()-c]
    return dict(E=e,H=h,accepted=accepted,calls=calls,moves=a.moves,sequence=a.trace,checks=stats),clock


def test(gepa):
    lib = engine(gepa)
    reports = []
    for j in range(8):
        for n,m in ((1,1),(3,4),(4,5),(5,5)):
            table = {str(k):[[3,(j*479+k*89+i*1907+(j+k*i)**3)%220000,2] for i in range(6)]
                     for k in range(n+m)}
            if j in (0,1):
                table = {str(k):[[3,j*3000000000,2] for i in range(6)] for k in range(n+m)}
            elif j in (2,3):
                for row in table.values():
                    for i,totals in enumerate(row):
                        totals[1] = 900-i*5
                        totals[0] = 3-j%2*i//2
            items = list(table)
            v,_ = decide(lib,table,items[:n],items[n:],2016+j)
            if j in (0,1):
                check(v["E"]==v["H"]==0)
            elif j==2:
                check(v["E"]==v["H"]==5)
            elif j==3:
                check(v["E"]==5 and v["H"]==1)
            reports.append(v)
    return dict(gepa=IMAGE,tests=len(reports),trace=digest(wire(reports)),
                calls=sum(r["calls"] for r in reports))


if __name__=="__main__":
    print(json.dumps(test(Path(sys.argv[1])),sort_keys=True,indent=2))
