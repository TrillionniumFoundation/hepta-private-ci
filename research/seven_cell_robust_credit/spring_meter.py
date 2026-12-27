"""Rotate C inference and compare marginal selection CPU on the saved GEPA trace."""
from pathlib import Path
from statistics import median
import resource
import sys
import time

from spring_apply import setup,use
from spring_choose import CONFIG,NAMES,SITES,START,check,choose,fingerprint,fit
from spring_choose import period,predict,read,split,visible,wire


def run(history,pre,test):
    points=list(setup(history,pre,test))
    check(len(points)==4 and all(d for _,_,d in points))
    saved=read("spring_score.json")
    lock=read("spring_lock.json")
    extra={}
    for s in SITES:
        a,_=period(s,"train",history)
        b,_=period(s,"pre",pre)
        p={name:split(predict(fit(a),visible(b),cfg)) for name,cfg in zip(NAMES,CONFIG,strict=True)}
        check(fingerprint(p)==lock["sites"][s]["pre"])
        extra[s]=p
    mixed={start:[] for start in START}
    for _ in range(7):
        for start in START:
            entries={s:lock["sites"][s]["starts"][start] for s in SITES}
            start_cpu=time.process_time_ns()
            chosen={s:choose(v["trace"],extra[s]) for s,v in entries.items()}
            mixed[start].append(time.process_time_ns()-start_cpu)
            check(all(chosen[s]==entries[s]["H"] for s in entries))
    methods=("relative","cache","gap","mix","E_cache","H_cache","E_relative","H_relative")
    rows=[]
    for i in range(len(methods)):
        for name in methods[i:]+methods[:i]:
            wall=time.perf_counter_ns()
            cpu=time.process_time_ns()
            predictions={s:use(t,x,{name:m[name]})[name] for s,_,(t,x,m,_) in points}
            cpu=time.process_time_ns()-cpu
            wall=time.perf_counter_ns()-wall
            check(all(fingerprint(predictions[s])==saved["sites"][s]["scores"][name]["hash"]
                      for s in SITES))
            rows.append([name,cpu,wall])
    return dict(rows=rows,extra_cpu=mixed,order=methods,process_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                cpu={n:median(t for k,t,_ in rows if k==n) for n in methods},
                wall={n:median(t for k,_,t in rows if k==n) for n in methods},
                lock=fingerprint(saved))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
