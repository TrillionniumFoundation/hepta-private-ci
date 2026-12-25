"""Independent integer and HIA comparisons for the threshold-crossing index."""
from collections import Counter
from fractions import Fraction as F
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns

from candidate_image import Candidate,Streams
from event_data import Q,inputs,sample
from event_fit import ident
from reactive_credit import fast,indexed,naive,prepare,replay,sign
from replay import HERE,digest,read,same
from write_interventions import baseline,path


def build(root):
    tasks={}
    for key in inputs():
        x,y,d=sample(root,key,"test")
        plan=read("event_lock.json")["sources"][key]["choices"]["event"]
        tasks[key]=prepare(x,y,d["b"],d["n"]-4,d["a"],*plan["option"][1:],plan["weights"])
    return tasks


def verify(api,root,tasks):
    counts=Counter()
    results={}
    for name,task in tasks.items():
        native=read("write_result.json")["sources"][name]["reactive"]
        x,_,info=sample(root,name,"test")
        choice=read("event_lock.json")["sources"][name]["choices"]["event"]["option"]
        h,images,pin=baseline(api,x,choice,counts)
        same(pin,read("event_score.json")["sources"][name]["scores"]["event"]["register"],"register")
        end=len(task.x)
        same([t[:2]+(t[3],) for t in h[:end]],
             list(zip(task.memory,task.trace,task.calendar,strict=True)),"integer path")
        src=h,images,task.residual,None
        ix=indexed(task)
        certain=0
        errors=[]
        grades=[]
        records=[]
        for t in task.positions:
            row=path(api,x,t,src,task.metric,choice,end,True,counts)
            records.append(row)
            num,shift,error,delta=ix[t]
            actual,calls=replay(task,t,ix[t])
            same([actual,calls,delta],[row["credit"],row["calls"],row["calls"]],"HIA vs exact replay")
            grades.append([t,actual,delta])
            if abs(num)>error<<shift:
                certain+=1
                same(sign(num),sign(actual),"interval")
            errors.append(float(F(abs((actual<<shift)-num),task.metric.den<<shift)))
        same(ident(records),native["digest"],"archived interventions")
        same(fast(task),naive(task),"all signs")
        results[name]=dict(writes=len(ix),certain=certain,replayed=len(ix)-certain,
                           max_error=max(errors),digest=ident(grades))
    same(counts["f0"],api.count[2],"register meter")
    return dict(sources=results,native=dict(counts),lock=read("candidate_check.json")["per_worker"]["lock"])


def dense(length):
    # Same deterministic prefix across lengths, every scored step is a write.
    x=[(1 if i%2==0 else -1)*(Q//4+((i*7919)%(Q//5))) for i in range(length+20)]
    y=[F(v,Q) for v in x]
    weights=[[0,Q//4,-Q//8],[0,-Q//2,Q//4]]
    trial=prepare(x,y,16,len(x)-4,16,Q//8,7,weights)
    same(len(trial.positions),length,"dense")
    return trial


def compare(tasks,rounds):
    def run(fn):
        t=perf_counter_ns()
        results=[fn(q) for q in tasks]
        return results,perf_counter_ns()-t
    expected,_=run(naive)
    same(run(fast)[0],expected,"warm")
    times=[]
    for i in range(rounds):
        order=(naive,fast) if i%2==0 else (fast,naive)
        elapsed={}
        for fn in order:
            y,elapsed[fn]=run(fn)
            same(y,expected,"timed signs")
        times.append([elapsed[naive],elapsed[fast]])
    wins=sum(a>b for a,b in times)
    paired=median(a/b for a,b in times)
    return dict(ns=times,median=[median(t) for t in zip(*times,strict=True)],ratio=paired,wins=wins,
                writes=sum(len(t.positions) for t in tasks),signs=ident(expected),
                replay_steps=sum(len(t.x)-i for t in tasks for i in t.positions),
                fallback_steps=sum(len(t.x)-i for t in tasks for i,(x,k,e,_) in indexed(t).items() if abs(x)<=e<<k))


def timing(root):
    trial=compare(list(build(root).values()),12)
    return dict(sources=trial,passed=trial["wins"]>=10 and trial["ratio"]>=1.10,
                dense={str(n):compare([dense(n)],4) for n in (64,128,256,512,1024)})


if __name__=="__main__":
    mode=sys.argv[1]
    root=Path(sys.argv[2]).resolve()
    if mode=="check":
        data=verify(Streams(Candidate(Path(sys.argv[3]).resolve())),root,build(root))
    elif mode=="time":
        data=timing(root)
    else:
        raise ValueError("check or time")
    data["pins"]={p:digest(HERE/p) for p in ("reactive_credit.py","reactive_check.py","write_adjoint.py",
                  "REACTIVE_PLAN.md","write_result.json")}
    print(json.dumps(data,sort_keys=True,indent=2))
