"""Exactly compare one-pass sensitivities, full BPTT and checkpointed BPTT on a fixed binned event stream."""
import argparse
import gc
import json
import math
import os
from pathlib import Path
import resource
from time import perf_counter
import numpy as np


def kernel(inp,mix,bank,slopes):
    z=np.tanh(inp@mix[:,:20].T+mix[:,20])
    loc=32*(z+1);idx=np.minimum(loc.astype(np.intp),63)
    D=slopes[idx];return bank[idx]+(loc-idx)[...,None,None]*D,D,32*(1-z*z)


def fit(x,y,mix,bank,obs,mu,sd,w,b,mode):
    batch,T,_=x.shape;block=T//6;spacing=math.ceil(math.sqrt(T));groups=math.ceil(T/spacing)
    slope=np.diff(bank,axis=0);s=np.zeros((batch,20,1,6));s[...,2]=1
    pooled=np.zeros((batch,6,20,3))
    if mode=='forward':
        ds=np.zeros((batch,20,21,6));dpool=np.zeros((batch,6,20,21,3))
        retained=ds.nbytes+dpool.nbytes
    if mode=='reverse':
        history=np.empty((T,batch,20,1,6));retained=history.nbytes
    if mode=='checkpoint':
        checks=np.empty((groups,batch,20,1,6));segment=np.empty((spacing,batch,20,1,6));retained=checks.nbytes+segment.nbytes
    for t in range(T):
        xx=x[:,t];K,D,zp=kernel(xx,mix,bank,slope);win=t//block
        if mode=='reverse':history[t]=s
        elif mode=='checkpoint' and t%spacing==0:checks[t//spacing]=s
        elif mode=='forward':
            u=np.c_[xx,np.ones(batch)];dloc=zp[...,None]*u[:,None,:]
            ds=ds@K+dloc[...,None]*(s@D)
            dpool[:,win]+=(ds@obs)/block
        s=s@K;pooled[:,win]+=(s@obs).reshape(batch,20,3)/block
    ix=(pooled.reshape(batch,360)-mu)/sd
    scores=ix@w+b;R=scores-y;loss=float(np.square(R).sum()/len(x));R*=2/len(x)
    hw=(w/sd[:,None]).T
    head=ix.T@R;bias=R.sum(0)
    component=(R@hw).reshape(batch,6,20,3)
    recomputed=0
    if mode=='forward':
        drive=np.einsum('bgcif,bgcf->ci',dpool,component,optimize=True)
    else:
        per=(obs@component[...,None])/block
        adj=np.zeros((batch,20,6,1));drive=np.zeros((20,21))
        def back(t,prior,adj):
            xx=x[:,t];K,D,zp=kernel(xx,mix,bank,slope);adj=adj+per[:,t//block]
            scalar=((prior@D)@adj)[:,:,0,0]*zp
            drive[:,:20]+=scalar.T@xx;drive[:,20]+=scalar.sum(0)
            return K@adj
        if mode=='reverse':
            for t in reversed(range(T)):adj=back(t,history[t],adj)
        else:
            for g in reversed(range(groups)):
                start=g*spacing;end=min(T,start+spacing);segment[0]=checks[g]
                for t in range(start,end-1):
                    K,_,_=kernel(x[:,t],mix,bank,slope);segment[t-start+1]=segment[t-start]@K;recomputed+=1
                for t in reversed(range(start,end)):adj=back(t,segment[t-start],adj)
    return np.r_[drive.ravel(),head.ravel(),bias],scores,loss,retained,recomputed


def resident():
    values={}
    for ln in Path('/proc/self/status').read_text().splitlines():
        if ln.startswith(('VmRSS:','VmHWM:')):values[ln.split(':')[0]]=int(ln.split()[1])*1024
    return values


def main(q):
    d=np.load(q.capsule);x=(np.log1p(d[str(q.ticks)].astype(float))-d['input_mu'])/d['input_sd'];y=np.eye(20)[d['labels'].astype(int)]
    mix=d['mix'];bank=d['kernel'];obs=d['obs'];mu=d['mu'];sd=d['sd'];w=d['w'];b=d['b']
    gc.collect();start=resident();durations=[]
    for rep in range(3):
        t=perf_counter();grad,scores,loss,retained,replayed=fit(x,y,mix,bank,obs,mu,sd,w,b,q.mode);durations.append(perf_counter()-t)
    finish=resident();fd=None;fd_sweep={}
    if q.ticks==48:
        rng=np.random.default_rng(2026);v=rng.normal(size=mix.shape);v/=np.linalg.norm(v)
        for eps in (1e-4,1e-5,1e-6):
            hi=fit(x,y,mix+eps*v,bank,obs,mu,sd,w,b,'reverse')[2]
            lo=fit(x,y,mix-eps*v,bank,obs,mu,sd,w,b,'reverse')[2]
            fd=abs((hi-lo)/(2*eps)-grad[:420]@v.ravel());fd_sweep[str(eps)]=fd
        assert fd<1e-7
    rec={'mode':q.mode,'ticks':q.ticks,'batch':len(y),'input_bytes':x.nbytes,'retained_history_or_forward_derivative_bytes':retained,
         'kernel_evaluations_per_stream':q.ticks*(1 if q.mode=='forward' else 2)+replayed,'within_segment_replay_ticks':replayed,
         'seconds':durations,'median_seconds':float(np.median(durations)),'resident_start':start,'resident_after_measurement':finish,
         'maximum_rss_delta_bytes':max(0,finish['VmHWM']-start['VmHWM']),'loss':loss,'finite_difference_absolute_error':fd,'finite_difference_sweep':fd_sweep,
         'cpu_affinity':sorted(os.sched_getaffinity(0)),'numpy':np.__version__,'normalized_input_stream_sha256':__import__('hashlib').sha256(x.tobytes()).hexdigest()}
    q.out.mkdir(exist_ok=True,parents=True);p=q.out/f'stream_{q.ticks}_{q.mode}'
    p.with_suffix('.json').write_text(json.dumps(rec,indent=2)+'\n');np.savez_compressed(p.with_suffix('.npz'),gradient=grad,scores=scores)
    print(q.ticks,q.mode,round(rec['median_seconds'],3),retained,rec['maximum_rss_delta_bytes'],flush=True)


if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('capsule',type=Path);a.add_argument('ticks',type=int);a.add_argument('mode',choices=('forward','reverse','checkpoint'));a.add_argument('out',type=Path);main(a.parse_args())
