"""Run all layers at all four shipped widths. Cache duplicate causal prefixes only."""
import os
os.environ.update(OPENBLAS_NUM_THREADS='2', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1')
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import resource
from time import perf_counter
import numpy as np

from probes import make, verify, SIZES, HERE, digest, check, Q, Native, verified_model, sha
from stem import F, law, word, rest
import math

FROZEN='9089c693a33a6553df8ffd144e1be7022b10413ef71563af64869c89ab1735a9'


def prefix_graph(x):
    levels=[]
    for k in range(3):
        _,idx,pos=np.unique(x[:,:k+1].reshape(len(x),-1),axis=0,
                            return_index=True,return_inverse=True)
        parent=last[idx] if k else None
        levels.append((x[idx,k],parent))
        last=pos
    return levels,last


def hidden(m,x,op):
    levels,last=prefix_graph(x)
    sizes=[len(z) for z,p in levels]
    h=np.concatenate([z for z,p in levels])@m.input.T
    b0,a0=rest()
    start=perf_counter()
    for l in range(m.layers):
        def affine(v,site):
            return v@m.matrix(l,site).T+m.bias(l,site)
        drive=affine(h,0)
        clock=affine(h,1)
        gate=affine(h,2)
        mix=np.empty_like(h)
        cursor=0
        for k,(z,parents) in enumerate(levels):
            n=len(z)
            if k<2:
                nb,na=(np.empty((n,m.d),np.int64) for _ in range(2))
            for j in range(0,n,96):
                segment=slice(j,min(j+96,n))
                batch=slice(cursor+j,cursor+segment.stop)
                if k:
                    b,a=B[parents[segment]],A[parents[segment]]
                else:
                    b=np.full((n,m.d),int(b0*Q),np.int64)
                    a=np.full((n,m.d),int(a0*Q),np.int64)
                q=tuple(word(v) for v in law(drive[batch],clock[batch]))
                b,a=op(q,b,a,l,k)
                if k<2:
                    nb[segment]=b
                    na[segment]=a
                mix[batch]=(b.astype(F)*(6/Q)-6*b0)/(1+np.exp(-np.clip(gate[batch],-50,50)))
            if k<2:
                B,A=nb,na
            cursor+=n
        del drive,clock,gate,B,A,nb,na,q,b,a
        h+=(m.gain/F(math.sqrt(m.layers)))*affine(mix,3)
        del mix
        if (l+1)%8==0:
            print(m.preset,'layer',l+1,'elapsed_s',round(perf_counter()-start,2),
                  'peak_KiB',resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,flush=True)
    return np.pad(h[-sizes[-1]:][last],((0,0),(0,1)),constant_values=1),sizes


def forward(size,output,keys_path):
    check(sha(HERE/'FREEZE.sha256')==FROZEN,'freeze')
    verify()
    x,y,group=make()
    info=dict(size=size,frozen=FROZEN,forward=sha(__file__),input=digest(x),
             target=digest(y),numpy=np.__version__,blas_threads=2)
    with TemporaryDirectory() as d:
        start=perf_counter()
        m=verified_model(size)
        op=Native(d)
        info.update(load_compile_s=perf_counter()-start)
        start=perf_counter()
        h,sizes=hidden(m,x,op)
        info.update(forward_s=perf_counter()-start,hia=op.report,width=m.d,layers=m.layers,
                    prefixes=sizes,shape=list(h.shape),keys=digest(h),head=digest(m.head))
        check(op.report['pairs']==sum(sizes)*m.d*m.layers,'calls')
        # Native recurrence recomputes and checks all pairs against NumPy.
        # Compare a representative subset with the original dense NumPy path.
        ix=np.r_[0,1,29,57,84,85:93,224,901,1888,2436,2437:2445,2478:2485]
        start=perf_counter()
        regular=m.run(x[ix])[0][:,-1]
        info.update(regular_s=perf_counter()-start,regular_rows=ix.tolist(),
            regular_key_max_abs=float(abs(regular-h[ix]).max()),
            regular_key_mean_abs=float(abs(regular-h[ix]).mean()),
            regular_base_score_max_abs=float(abs(regular@m.head.T-h[ix]@m.head.T).max()))
        check(info['regular_key_max_abs']<1e-4,'unexpected replay mismatch')
        with keys_path.open('xb') as f:
            np.savez(f,h=h,regular=regular)
        info.update(peak_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                    regular_key_hash=digest(regular))
        print(size,info['forward_s'],info['regular_key_max_abs'],info['peak_KiB'],flush=True)
        with output.open('x') as f:
            json.dump(info,f,indent=2,allow_nan=False)
            f.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('size',choices=SIZES)
    p.add_argument('output',type=Path)
    p.add_argument('keys_path',type=Path)
    args=p.parse_args()
    forward(args.size,args.output,args.keys_path)
