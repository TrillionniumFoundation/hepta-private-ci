"""Matched clocks and byte-equal forecasts on the frozen four-site comparison."""
from collections import deque
from datetime import date
from statistics import median
from pathlib import Path
import resource
import sys
import time

from spring_native import CONFIG,NAMES,S,check,compact,fingerprint,fused,load,read,setup,use,wire

ALGS=("original","fused","queues","hia")
ORDER=((0,1,3,2),(1,2,0,3),(2,3,1,0),(3,0,2,1))


def queues(table,batch,choice):
    first,second,u=choice
    width,a=CONFIG[NAMES.index(first)] or (0,4)
    other,b=CONFIG[NAMES.index(second)] or (0,4)
    keys=[None]*7
    values=[None]*7
    long=[deque() for _ in table]
    short=[deque() for _ in table]
    pos=[0]*48
    add=[0]*48
    result=[]
    for stamp,xs in batch:
        d=date.fromisoformat(stamp).toordinal()
        idx=d%7
        old=values[idx] if keys[idx]==d-7 else [None]*24
        keys[idx]=d
        next_day=[None]*24
        values[idx]=next_day
        for h,g,x in xs:
            next_day[h]=x
            left,right=long[g],short[g]
            if old[h] is not None:
                event=int(abs(x-old[h])>20)
                result_day=(d,event)
                left.append(result_day)
                right.append(result_day)
                pos[g]+=event
                add[g]+=event
            while left and left[0][0]<=d-width:
                pos[g]-=left.popleft()[1]
            while right and right[0][0]<=d-other:
                add[g]-=right.popleft()[1]
            p=table[g]
            lp=(a*p+pos[g]*S)//(a+len(left))
            rp=(b*p+add[g]*S)//(b+len(right))
            result.append((16-u)*lp+u*rp)
    return result


def run(history,pre,test,artifacts):
    material=list(setup(history,pre,test))
    saved=read("spring_score.json")
    keep,op=load(artifacts)
    check(len(material)==4 and all(m for _,_,m in material))
    results={}
    for name in ("cache","gap","H_cache","H_relative","E_cache","E_relative"):
        rows=[]
        for order in ORDER+ORDER[::-1]:
            for code in order:
                method=ALGS[code]
                wall=time.perf_counter_ns()
                cpu=time.process_time_ns()
                if method=="original":
                    got={s:use(t,x,{name:m[name]})[name] for s,_,(t,x,m,_) in material}
                elif method=="hia":
                    got={s:compact(t,x,m[name],op) for s,_,(t,x,m,_) in material}
                else:
                    impl=fused if method=="fused" else queues
                    got={s:impl(t,x,m[name]) for s,_,(t,x,m,_) in material}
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
