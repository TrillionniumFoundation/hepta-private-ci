"""Matched clocks and byte-equal forecasts on the frozen four-site comparison."""
from collections import deque
from datetime import date
from statistics import median
from pathlib import Path
import resource
import sys
import time

from spring_native import CONFIG,NAMES,S,check,compact,fingerprint,fused,load,read,setup,use,wire

from spring_prefix import prefix

ALGS=("original","prefix","direct","memo")
ORDER=((0,1,3,2),(1,2,0,3),(2,3,1,0),(3,0,2,1))


def run(history,pre,test,artifacts):
    material=list(setup(history,pre,test))
    saved=read("spring_score.json")
    keep,op=load(artifacts)
    check(len(material)==4 and all(m for _,_,m in material))
    results={}
    for name in ("relative","cache","gap","H_cache","H_relative","E_cache","E_relative"):
        rows=[]
        for order in ORDER+ORDER[::-1]:
            for code in order:
                method=ALGS[code]
                wall=time.perf_counter_ns()
                cpu=time.process_time_ns()
                if method=="original":
                    got={s:use(t,x,{name:m[name]})[name] for s,_,(t,x,m,_) in material}
                else:
                    impl=None if method=="prefix" else op
                    got={s:prefix(t,x,m[name],impl,method=="memo") for s,_,(t,x,m,_) in material}
                cpu=time.process_time_ns()-cpu
                wall=time.perf_counter_ns()-wall
                check(all(fingerprint(p)==saved["sites"][s]["scores"][name]["hash"]
                          for s,p in got.items()))
                rows.append([method,cpu,wall])
        stats={alg:[median(row[j] for row in rows if row[0]==alg) for j in (1,2)] for alg in ALGS}
        results[name]=dict(rows=rows,stats=stats)
    return dict(panels=results,prior=fingerprint(saved),process_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
