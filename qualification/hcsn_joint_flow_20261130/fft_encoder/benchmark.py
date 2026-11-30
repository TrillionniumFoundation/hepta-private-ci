"""Paired, warmed CPU primitive timings against a vectorized stable dense baseline."""
import argparse,json,sys,tracemalloc
from pathlib import Path
from time import perf_counter
import numpy as np
from scipy.special import ndtr
from threadpoolctl import threadpool_limits
p=argparse.ArgumentParser();p.add_argument("resolution",type=Path);p.add_argument("--out",type=Path,default=Path("benchmark.json"));a=p.parse_args();sys.path.insert(0,str(a.resolution.resolve()))
from fast import transition
from resolution import grid,DT,W,S

def dense(p,mu,delta,g):
    edge=np.r_[0.,(g[1:]+g[:-1])/2,np.inf];x=(g[None,:]-delta[:,None])[:,:,None]
    pos=x>0;x=np.maximum(x,0);step=mu[:,None,None]*DT
    c=np.exp(-2*mu[:,None,None]*x/S**2)
    def band(z):
        lo=z[:,:,:-1];hi=z[:,:,1:]
        return np.where(lo+hi>0,ndtr(-lo)-ndtr(-hi),ndtr(hi)-ndtr(lo))
    K=np.maximum(band((edge-x-step)/W)-c*band((edge+x-step)/W),0.)*pos
    f=np.where(pos,ndtr((-x-step)/W)+c*ndtr((-x+step)/W),1.)[:,:,0]
    return np.einsum('bi,bij->bj',p,K),np.sum(p*f,axis=1)

rng=np.random.default_rng(9049);out=[]
with threadpool_limits(limits=1):
  for k,cap in [(1,.56),(2,1.16),(4,2.06)]:
    g=grid(k,cap);n=32;w=rng.uniform(-.18,.18,n);mu=rng.uniform(-.35,.25,n);p=rng.dirichlet(np.ones(len(g))*.5,size=n)
    def call(f):return f(p,mu,w,g)
    x,h=call(dense);v,s,_=call(transition);assert np.max(abs(v-x))<1e-12
    record=dict(bins=len(g),batch=n,max_error=float(np.maximum(abs(v-x).max(),abs(s-h).max())))
    for nm,op in [('dense',dense),('fft',transition)]:
        call(op);times=[]
        for _ in range(7):
            tic=perf_counter();call(op);times.append(perf_counter()-tic)
        tracemalloc.start();call(op);_,peak=tracemalloc.get_traced_memory();tracemalloc.stop()
        record[nm]=dict(seconds_median=float(np.median(times)),seconds=times,tracked_alloc_bytes=peak)
    out.append(record)
a.out.write_text(json.dumps(out,indent=2)+"\n");print([(r['bins'],r['dense']['seconds_median']/r['fft']['seconds_median']) for r in out])
