"""Interleaved F32 measurements. Common prevalidated raw event tensors, no score cache."""
import os,sys,json,time,tracemalloc,gc
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
if any(os.environ.get(k)!='1' for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS')):
    raise ValueError('single thread required')
import numpy as np
from controls import events,Hcsn,Table,Packed,tier,need,DT,R
import model

def stats(v):
    return dict(min=float(min(v)),median=float(np.median(v)),max=float(max(v)),us_per_pair=v)
def batches(progs,x,rounds,solo):
    keys=list(progs)
    num=len(keys)
    loops=160 if solo else 1
    counters={k:([],[]) for k in keys}
    support=set()
    # Each round uses exactly the same input tensors for every arm, and rotated arm order.
    for r in range(rounds):
        if solo:
            idx=[(637*(r*loops+t)+37)%R for t in range(loops)]
            tensors=[x[k:k+1] for k in idx]
            support.update(idx)
        else:
            tensors=[x]
            support.update(range(R))
        denom=loops*len(tensors[0])*1000
        for j in range(num):
            k=keys[(j+r)%num]
            call=progs[k]
            c=time.process_time_ns()
            a=time.perf_counter_ns()
            for sample in tensors:
                out=call(sample)
                del out
            b=time.perf_counter_ns()
            d=time.process_time_ns()
            counters[k][0].append((b-a)/denom)
            counters[k][1].append((d-c)/denom)
    need(len(support)==R)
    return dict(records=len(tensors[0]),rounds=rounds,calls_per_round=loops,streams=len(support),
              times={k:dict(wall=stats(v[0]),cpu=stats(v[1])) for k,v in counters.items()})

def extra(progs,x):
    out={}
    for k,f in progs.items():
        gc.collect()
        tracemalloc.start()
        a=f(x)
        peak=tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        need(a.dtype==DT)
        out[k]=int(peak)
    return out
def suite():
    x=events()
    model.pair(x)
    a=model.load()
    h=Hcsn()
    labels=tier.oracle()
    direct=Table(labels)
    small=Packed(labels)
    progs=dict(attention_full=a.forward,attention_last=lambda v:a.forward(v,last=True),
               attention_algebra=a.collapsed,hcsn_physical=h.physical,hcsn_tied=h.forward,
               hcsn_contracted=h.contracted,table_i8=direct.forward,table_packed=small.forward)
    # Warmup, mandatory full batch semantics, selected singleton semantics.
    for f in progs.values():
        v=f(x)
        need(v.dtype==DT and tier.check(v.reshape(11,128,23))['pass'])
        for i in (0,21,345,997,1407):
            z=f(x[i:i+1])
            t=labels[i//128,i%128]
            need(z.shape==(1,23) and np.all(((z*t)>=.90)|(t==0)))
    one=batches(progs,x,9,True)
    many=batches(progs,x,9,False)
    return dict(single=one,batch=many,traced_peak_bytes=dict(single=extra(progs,x[:1]),batch=extra(progs,x)),
                numpy=np.__version__,python=sys.version.split()[0],threads=1)
if __name__=='__main__':
    print(json.dumps(suite(),sort_keys=True,indent=1))
