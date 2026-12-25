"""How much of the measured debit time is the Python boundary or scalar linkage?"""
from ctypes import (CDLL,POINTER,c_uint16 as h,c_uint32 as i,c_uint64 as u,c_void_p,c_int,cast)
from pathlib import Path
from random import Random
from statistics import median
import json
import os
import subprocess
import tempfile

from exposure_check import ready,sha,table,check,CAP,REFUSE


def run():
    kit=Path(os.environ["HIA_KIT"])
    squares=ready("squares",kit/"squares.so")
    debit=ready("holdback",kit/"holdback.so")
    tab=(i*65536)(*table(squares))
    names=["hia_table","c_table_call","c_table_inline","c_multiply_inline"]
    file=Path("debit-timing.json")
    check(not file.exists())
    data=[]
    args=["gcc","-O3","-std=c11","-D_POSIX_C_SOURCE=200809L","-Wall","-Wextra","-Werror",
          "-fPIC","-shared","debit_timing.c","-o"]
    version=subprocess.check_output(["gcc","-dumpfullversion"],text=True).strip()
    with tempfile.TemporaryDirectory() as folder:
        obj=Path(folder)/"run.so"
        subprocess.run(args+[str(obj)],check=True)
        lib=CDLL(str(obj))
        f=lib.price_batch
        f.argtypes=[i,c_void_p,POINTER(i),i,POINTER(h),POINTER(h),i,u,i,POINTER(u)]
        f.restype=c_int
        seed=Random(712258)
        for span,n in ((255,768),(65535,8000),(255,6144)):
            x=(h*n)(*[seed.randint(0,span) for _ in range(n)])
            y=(h*n)(*[seed.randint(0,span) for _ in range(n)])
            costs=[max((b-t)**2-(a-t)**2 for t in (0,span)) for a,b in zip(x,y)]
            for fail in (False,True):
                total=sum(costs)
                cash=sum(costs[:n//2]) if fail else total+1
                left=cash
                for k,val in enumerate(costs,1):
                    left-=val
                    if left<0:
                        left=REFUSE
                        break
                check(fail==(left==REFUSE) and cash<=CAP)
                count=(400000+k-1)//k
                times=[[] for _ in names]
                for j in range(25):
                    # Four cyclic orders per randomized starting permutation.
                    if (j-1)%4==0 or not j:
                        order=seed.sample(range(4),4)
                    for idx in order:
                        stats=(u*4)()
                        style=max(0,idx-1)
                        fn=debit if idx==0 else lib.baseline
                        code=f(style,cast(fn,c_void_p),tab,n,x,y,span,cash,count,stats)
                        check(code==0 and list(stats[:3])==[k*count,left*count,left] and stats[3]>0)
                        if j:
                            times[idx].append(stats[3]/stats[0])
                    order=order[1:]+order[:1]
                data.append(dict(span=span,length=n,refusal=fail,visited=k,repeats=count,
                                 medians=list(map(median,times)),ns=times))
        objhash=sha(obj)
    files=["debit_timing.c","debit_timing.py","exposure_check.py","exposure-check.json",
           "holdback-build.json","squares-build.json"]
    with file.open("x")as out:
        print(json.dumps(dict(sources={k:sha(k)for k in files},methods=names,measurements=data,
               clock="thread_cpu",compiler=version,flags=args[:-1],harness=objhash,
               generated_numbers_only=True),indent=2,sort_keys=True,allow_nan=False),file=out)
    for row in data:
        print(row["length"],row["refusal"],[round(x,3) for x in row["medians"]])


if __name__=="__main__":
    run()
