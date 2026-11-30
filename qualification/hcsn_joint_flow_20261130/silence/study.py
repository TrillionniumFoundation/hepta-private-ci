"""Verify positive and negative cases and measure identical forward/VJP outputs."""
import argparse
import hashlib
import json
import os
import platform
import subprocess
import tempfile
import time
import sys
from pathlib import Path

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.linalg import expm_multiply
import scipy
from threadpoolctl import threadpool_limits
from model import HERE, DEFAULT, DRIVES, Observer, Runner, initial, kernels, counterexample


def bar(n):
    return np.r_[np.linspace(-.03,.13,13),.75/n,.01/n,-.013/n]


def independent(geom,theta,seq):
    x=initial(geom)[:13].copy(); reward=np.zeros(3)
    reset=np.zeros(12);i=np.searchsorted(geom.x,theta[2])
    reset[i]=(theta[2]-geom.x[i-1])/(geom.x[i]-geom.x[i-1])
    reset[i-1]=1-reset[i]
    operators=[csr_matrix((.25*geom.generator(theta[0]+theta[1]*v,False)).T)
               for v in DRIVES]
    for s in seq:
        stepped=expm_multiply(operators[s],np.r_[0.,x[1:]])
        stepped[1:]+=x[0]*reset
        x=stepped
        reward += np.r_[x[0],x[1:]@(geom.quote+DRIVES[s]*geom.slope)]
    return np.r_[x,reward]


def oracle(geom,r):
    seq=np.array([0]*49+[1]*3+[0]*7+[2]*12,dtype=np.int32)
    init=initial(geom);w=bar(len(seq))
    mats,dm=kernels(geom,DEFAULT)
    out,gx,gparam=r.apply(seq,mats,dm,init,w,'jump')
    ref=independent(geom,DEFAULT,seq)
    eps=1e-5;fd=[]
    for direction in np.eye(3):
        upper=independent(geom,DEFAULT+eps*direction,seq)
        lower=independent(geom,DEFAULT-eps*direction,seq)
        fd.append(float(w@((upper-lower)/(2*eps))))
    blockcheck=0.
    from scipy.linalg import expm
    for q,v in enumerate(DRIVES):
        # Independent block-diagonal matrix formula for drift Frechet.
        raw=.25*geom.generator(DEFAULT[0]+DEFAULT[1]*v,False)
        deriv=.25*geom.generator(DEFAULT[0]+DEFAULT[1]*v,True)
        stack=np.block([[raw,deriv],[np.zeros_like(raw),raw]])
        e=expm(stack)[:13,13:];e[0]=0
        blockcheck=max(blockcheck,float(np.max(abs(e-dm[q,0,:13,:13]))))
    rng=np.random.default_rng(811)
    vec=rng.normal(size=len(init))
    a=r.forward(seq,mats,init+eps*vec,'dense')
    b=r.forward(seq,mats,init-eps*vec,'dense')
    init_diff=abs(w@((a-b)/(2*eps))-gx@vec)
    result=dict(sparse_forward_abs_max=float(max(abs(out-ref))),
        sparse_vjp_fd_abs_max=float(max(abs(gparam-fd))),
        frechet_block_abs_max=blockcheck,initial_vjp_direction_abs_error=float(init_diff),
        analytic_vjp=gparam.tolist(),independent_vjp=fd)
    assert result['sparse_forward_abs_max']<5e-9 and max(abs(gparam-fd))<1e-7 and init_diff<1e-7
    return result


def stream(n,dwell,irregular=False):
    if not irregular:
        return np.ascontiguousarray(np.repeat(np.arange((n+dwell-1)//dwell)%3,dwell)[:n],dtype=np.int32)
    rng=np.random.default_rng(7445)
    parts=[];count=0;k=0
    while count<n:
        t=min(n-count,rng.geometric(1/dwell));count+=t
        parts.append(np.full(t,k%3,dtype=np.int32));k+=1
    return np.concatenate(parts)


def compare(name,seqs,r,geom,reps):
    mats,dm=kernels(geom,DEFAULT);init=initial(geom)
    encoded=[r.encode(s) for s in seqs]
    ws=[bar(len(s)) for s in seqs]
    maxima=dict(raw_state=0.,reward=0.,initial_vjp=0.,parameter_vjp=0.,forward_alone=0.)
    max_reward=0.
    mass_off=0.
    for seq,(keys,lengths),w in zip(seqs,encoded,ws):
        a,g,p=r.apply(seq,mats,dm,init,w,'dense')
        b,h,q=r.apply(seq,mats,dm,init,w,'jump',(keys,lengths))
        f=r.forward(seq,mats,init,'jump',(keys,lengths))
        for key,val in [('raw_state',abs(a[:13]-b[:13])),('reward',abs(a[13:]-b[13:])),
                        ('initial_vjp',abs(g-h)),('parameter_vjp',abs(p-q)),('forward_alone',abs(f-b))]:
            maxima[key]=max(maxima[key],float(max(val)))
        max_reward=max(max_reward,float(max(abs(a[13:]))))
        mass_off=max(mass_off,abs(float(a[:13].sum()-1)),abs(float(b[:13].sum()-1)))
    tick_count=sum(map(len,seqs))
    symbol_count=int(sum(np.count_nonzero(s) for s in seqs))
    runs=sum(len(keys) for keys,_ in encoded)
    blocks=sum(sum(int(n).bit_count() for n in lengths) for _,lengths in encoded)
    clocks={}
    def clock(tag,train,mode,prepacked,rebuild):
        for _ in range(1): execute(train,mode,prepacked,rebuild)
        clocks[tag]=[]
    def execute(train,mode,prepacked,rebuild):
        m,k=kernels(geom,DEFAULT) if rebuild else (mats,dm)
        for s,e,w in zip(seqs,encoded,ws):
            if train:r.apply(s,m,k,init,w,mode,e if prepacked else None)
            else:r.forward(s,m,init,mode,e if prepacked else None)
    trials=[('dense_forward',False,'dense',False,False),
            ('jump_forward',False,'jump',False,False),
            ('dense_vjp',True,'dense',False,False),('jump_vjp',True,'jump',False,False),
            ('packed_jump_vjp',True,'jump',True,False),
            ('rebuilt_dense_vjp',True,'dense',False,True),('rebuilt_jump_vjp',True,'jump',False,True)]
    for settings in trials:clock(*settings)
    for j in range(reps):
        for tag,*knobs in (trials if j%2==0 else reversed(trials)):
            start=time.perf_counter_ns(); execute(*knobs)
            clocks[tag].append((time.perf_counter_ns()-start)*1e-6)
    med={k:float(np.median(v)) for k,v in clocks.items()}
    return dict(name=name,sequences=len(seqs),ticks=tick_count,nonzero_symbols=symbol_count,
        runs=runs,dyadic_vector_applications=blocks,raw_state_and_sum_errors=maxima,
        max_raw_reward=max_reward,mass_residual=mass_off,
        passes=bool(maxima['raw_state']<1e-6 and maxima['reward']<1e-6
                    and maxima['initial_vjp']<1e-7 and maxima['parameter_vjp']<1e-7),
        median_ms=med,trials_ms=clocks,ratio_dense_over_jump=dict(forward=med['dense_forward']/med['jump_forward'],
        vjp=med['dense_vjp']/med['jump_vjp'],rebuild_vjp=med['rebuilt_dense_vjp']/med['rebuilt_jump_vjp']))


def main(args):
    temp=tempfile.TemporaryDirectory();shared=Path(temp.name)/'transport.so'
    started=time.perf_counter()
    subprocess.run(['cc','-std=c11','-O3','-fPIC','-shared',str(HERE/'transport.c'),'-o',str(shared)],check=True)
    compiled=time.perf_counter()-started
    runner=Runner(shared)
    t=time.perf_counter();geom=Observer();setup=time.perf_counter()-t
    with threadpool_limits(limits=1):
        negative=counterexample();reference=oracle(geom,runner)
        cases=[compare('dwell_'+str(k),[stream(32768,k)],runner,geom,args.reps) for k in [1,4,16,64,256,1024,4096]]
        cases.append(compare('irregular_256',[stream(32768,256,True)],runner,geom,args.reps))
        t=time.perf_counter()
        with np.load(HERE/'inputs.npz') as inp:
            real={prefix:[np.ascontiguousarray(np.repeat(*inp[k]),dtype=np.int32)
                          for k in inp.files if k.startswith(prefix)] for prefix in ('uea','allen')}
        decode=time.perf_counter()-t
        for prefix,seqs in real.items():
            cases.append(compare(prefix,seqs,runner,geom,args.reps))
    output=dict(environment=dict(platform=platform.platform(),python=platform.python_version(),
                    numpy=np.__version__,scipy=scipy.__version__,threads=1,
                    compiler=subprocess.check_output(['cc','--version'],text=True).splitlines()[0],
                    cpu_affinity=len(os.sched_getaffinity(0))),reference=reference,
        compile_seconds=compiled,geometry_init_seconds=setup,decode_seconds=decode,
        input_sha256=hashlib.sha256((HERE/'inputs.npz').read_bytes()).hexdigest(),
        counterexamples=negative,cases=cases)
    print(json.dumps(output,indent=2))
    temp.cleanup()


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--repo',type=Path);p.add_argument('--reps',type=int,default=9)
    main(p.parse_args())
