"""Check the first insolvency against exact prefix sums, then compare equivalent links."""
from ctypes import (CDLL,POINTER,c_uint16 as h,c_uint32 as i,c_uint64 as u,c_void_p,c_int,cast)
from pathlib import Path
from random import Random
from statistics import median
from bisect import bisect_right
import itertools
import json
import os
import subprocess
import tempfile

from exposure_check import ready,sha,table,check,CAP,REFUSE
from holdbatch_work import workload


def trial():
    kit=Path(os.environ["HIA_KIT"])
    tab=(i*65536)(*table(ready("squares",kit/"squares.so")))
    fn=ready("holdbatch",kit/"holdbatch.so")
    for probe in workload(True)["cases"]:
        check(fn(*probe["arguments"])==probe["expected"]["values"][0])
    path=Path("block-timing.json")
    check(not path.exists())
    flags=["gcc","-O3","-std=c11","-D_POSIX_C_SOURCE=200809L","-Wall","-Wextra","-Werror",
           "-fPIC","-shared","block_timing.c"]
    stats=(u*5)()
    rows=[]
    with tempfile.TemporaryDirectory() as folder:
        obj=Path(folder)/"batch.so"
        subprocess.run(flags+["-o",str(obj)],check=True)
        lib=CDLL(str(obj))
        f=lib.blocks
        f.argtypes=[c_void_p,POINTER(i),i,POINTER(h),POINTER(h),i,u,i,i,POINTER(u)]
        f.restype=c_int
        def settle(fn,span,x,y,cash,width,k,left,repeat=1):
            err=f(cast(fn,c_void_p),tab,len(x),x,y,span,cash,repeat,width,stats)
            check(err==0 and list(stats[:3])==[k*repeat,left*repeat,left] and stats[3]>0)
            return stats[3]/stats[0], stats[4]//repeat
        def sums(x,y,span):
            due=[max((b-t)**2-(a-t)**2 for t in (0,span)) for a,b in zip(x,y)]
            return list(itertools.accumulate(due))
        count=bad=0
        rng=Random(7712)
        for span in (255,65535):
            for n in (1,2,3,7,17,31,64,129,257,1025,16000):
                for kind in range(5):
                    x=(h*n)(*[rng.randint(0,span) for _ in range(n)])
                    y=(h*n)(*[a if kind==0 or (kind==1 and j%7) else
                              span if kind==2 else 0 if kind==3 else rng.randint(0,span)
                              for j,a in enumerate(x)])
                    total=sums(x,y,span)
                    gates=([0,n//2,n-1] if n>255 else range(n))
                    budgets={0,CAP}
                    for m in gates:
                        budgets.update((total[m],max(0,total[m]-1)))
                    for cash in sorted(budgets):
                        base=bisect_right(total,cash)
                        k=min(n,base+1)
                        left=cash-total[-1] if base==n else REFUSE
                        for width in sorted(set((1,2,7,32,128,n))):
                            settle(fn,span,x,y,cash,width,k,left)
                            count+=1
                            bad+=left==REFUSE
        rng=Random(712258)
        for span,n in ((255,768),(65535,8000),(255,6144)):
            x=(h*n)(*[rng.randint(0,span) for _ in range(n)])
            y=(h*n)(*[rng.randint(0,span) for _ in range(n)])
            total=sums(x,y,span)
            for fail in (False,True):
                cash=total[n//2-1] if fail else total[-1]+1
                k=bisect_right(total,cash)
                stop=min(n,k+1)
                rest=REFUSE if k<n else 1
                check((rest==REFUSE)==fail)
                repeat=(210000+stop-1)//stop
                widths=(1,16,64,256,n)
                variants=list(itertools.product((0,1),widths))
                times=[[]for _ in variants]
                calls=[0]*len(variants)
                for j in range(21):
                    if j in (0,1,11):
                        order=rng.sample(range(len(variants)),len(variants))
                    for idx in order:
                        cpu,width=variants[idx]
                        elapsed,links=settle(lib.aggregate if cpu else fn,span,x,y,cash,width,stop,rest,repeat)
                        if j:
                            times[idx].append(elapsed)
                        if calls[idx]:
                            check(calls[idx]==links)
                        calls[idx]=links
                    order=order[1:]+order[:1]
                rows.append(dict(length=n,refusal=fail,visited=stop,repeat=repeat,widths=widths,
                                 median_ns=list(map(median,times)),durations=times,links=calls))
        objhash=sha(obj)
    files=["block_timing.py","block_timing.c","debit_timing.c","holdbatch_work.py",
           "holdbatch.hia","holdbatch-build.json","squares-build.json","exposure_check.py"]
    with path.open("x")as out:
        print(json.dumps(dict(sources={k:sha(k) for k in files},rows=rows,workload=len(workload(True)["cases"]),
                 comparisons=count,insufficient=bad,methods=["HIA","C"],clock="thread_cpu",
                 flags=flags,harness=objhash,generated_numbers_only=True),sort_keys=True,allow_nan=False,indent=2),file=out)
    print(count,bad)
    for r in rows:
        print(r["length"],r["refusal"],[round(z,2) for z in r["median_ns"]],r["links"][:5])


if __name__=="__main__":
    trial()
