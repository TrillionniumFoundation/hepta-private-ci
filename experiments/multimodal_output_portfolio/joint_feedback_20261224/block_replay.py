"""Compare the first insolvency and balance on every real E64 blind transaction."""
from pathlib import Path
import os
import tempfile
import subprocess
from ctypes import (CDLL,POINTER,c_uint16 as h,c_uint32 as i,c_uint64 as u,c_void_p,c_int,cast)
from random import Random
from time import monotonic

import numpy as np
import torch

from exposure_check import ready,table,REFUSE,check
from sure_edit import (Replay,BOUNDS,choose,read,file_hash,output,peak,layout,settlement,Q)
from holdbatch_work import workload


def library(obj):
    lib=CDLL(str(obj.resolve()))
    lib.blocks.argtypes=[c_void_p,POINTER(i),i,POINTER(h),POINTER(h),i,u,i,i,POINTER(u)]
    lib.blocks.restype=c_int
    lib.price_batch.argtypes=[i,c_void_p,POINTER(i),i,POINTER(h),POINTER(h),i,u,i,POINTER(u)]
    lib.price_batch.restype=c_int
    return lib


def replay(lib,unit,batch,tab,x,y,span,cash,price,stats,rng):
    check(min(x.min(),y.min())>=0 and max(x.max(),y.max())<=span and len(x)==len(y))
    n=len(x)
    prefix=np.cumsum(np.maximum(y*y-x*x,(span-y)**2-(span-x)**2))
    count=int(np.searchsorted(prefix,cash,side="right"))
    visits=min(count+1,n)
    if price is not None:
        check(count==n and prefix[-1]==price)
        end=cash-price
    else:
        check(count<n)
        end=REFUSE
    a=np.ascontiguousarray(x,np.uint16)
    b=np.ascontiguousarray(y,np.uint16)
    args=[tab,n,a.ctypes.data_as(POINTER(h)),b.ctypes.data_as(POINTER(h)),span,cash,8]
    record=(u*5)()
    for k in rng.sample(list(stats),len(stats)):
        if k=="scalar":
            err=lib.price_batch(0,cast(unit,c_void_p),*args,record)
            calls=visits
        else:
            f=lib.aggregate if k=="c64" else batch
            err=lib.blocks(cast(f,c_void_p),*args,64,record)
            calls=record[4]//8
            check(1<=calls<=((visits+63)//64)+(6 if price is None else 0))
        check(err==0 and list(record[:3])==[visits*8,end*8,end] and record[3]>0)
        row=stats[k][int(price is None)]
        for key,value in zip(row,(1,calls,visits,record[3]),strict=True):
            row[key]+=value


@torch.no_grad()
def run(w,source,model,dst,phase):
    begin=monotonic()
    dest=w/("block-"+phase+".json")
    check(not dest.exists() and phase in ("training","evaluation"))
    previous="exposure-"+phase+".json"
    names=["block_replay.py","block_timing.c","debit_timing.c","holdbatch.hia","holdbatch_work.py",
           "holdbatch-build.json","exposure_check.py","squares-build.json","holdback-build.json",
           "sure_edit.py","terminal-edit-training.json","ticks-training.json","blend-training.json",previous]
    ref=read(w/previous)
    check(all(file_hash(w/k)==v for k,v in ref["sources"].items()))
    flags=["gcc","-std=c11","-D_POSIX_C_SOURCE=200809L","-Wall","-Wextra","-Werror",
           "-O3","-shared","-fPIC","block_timing.c"]
    version=subprocess.check_output(["gcc","-dumpfullversion"],text=True).strip()
    original=Path.cwd()
    try:
        os.chdir(w)
        unit=ready("holdback",Path("terminal-holdback-74.so"))
        fn=ready("holdbatch",Path("terminal-holdbatch-78.so"))
        squares=ready("squares",Path("terminal-squares-74.so"))
        table0=(i*65536)(*table(squares))
        for z in workload(True)["cases"]:
            check(fn(*z["arguments"])==z["expected"]["values"][0])
        with tempfile.TemporaryDirectory(dir=".") as temp:
            obj=Path(temp)/"measure.so"
            subprocess.run(flags+["-o",str(obj)],check=True)
            lib=library(obj)
            fingerprint=file_hash(obj)
    finally:
        os.chdir(original)
    seed=read(w/"blend-training.json")["plans"]["signal_fixed_0"]["choices"][2]["units"]
    orders=read(w/"ticks-training.json")["decisions"]["signal_fixed_0"]["order"]
    path=w/"terminal-edit.npz"
    check(read(w/"terminal-edit-training.json")["edits"]==file_hash(path))
    with np.load(path,allow_pickle=False) as data:
        edits=[data["plain2"+str(h)] for h in range(3)]
    obj=Replay(w,source,model,dst,phase)
    rng=Random(7831)
    stats={k:[dict(orders=0,links=0,coordinates=0,ns=0) for _ in range(2)] for k in ("scalar","hia64","c64")}
    for j in range(8):
        observed,_,groups,*_=choose(obj,j,orders,seed,edits)
        for a,mask in enumerate(layout()):
            lo,hi=BOUNDS[a]
            for code,cash,items,endpoints in groups[a]:
                x=code[mask]-lo
                gap=code[~mask]-observed[a][~mask]
                check(cash==int(gap@gap))
                for k,(share,due,d) in items.items():
                    replay(lib,unit,fn,table0,x,x+d,hi-lo,cash,due,stats,rng)
                    if share<Q:
                        y=settlement(x,endpoints[k]-lo,0,share+1,Q)
                        replay(lib,unit,fn,table0,x,y,hi-lo,cash,None,stats,rng)
        print(phase,j+1,stats["hia64"][0]["links"],flush=True)
    for variant in stats.values():
        for k,label in enumerate(("success","failure")):
            check(variant[k]["coordinates"]==ref["calls"][label])
    obj.verify()
    output(dest,dict(sources={k:file_hash(w/k) for k in names},n=8,phase=phase,clock="thread_cpu",
           repeats=8,stats=stats,compiler=version,flags=flags,harness=fingerprint,
           seconds=monotonic()-begin,peak_kib=peak()))
