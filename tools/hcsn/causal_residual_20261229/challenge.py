"""Authored nonrandom valid three-event inputs, not used to solve any weights."""
from pathlib import Path
import sys
import os
os.environ.update(OPENBLAS_NUM_THREADS='2',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
import json
from tempfile import TemporaryDirectory
import argparse
from time import perf_counter
import resource
import numpy as np

HERE=Path(__file__).resolve().parent
CAP=HERE.parent/'causal_capacity_20261229'
sys.path.insert(0,str(CAP))
from forward import hidden
from probes import make,check,target,digest,sha,verify,SIZES,verified_model,Native,Q,TOL


def challenges():
    x=[]
    spans={}
    for group in ('dense','distractor','cancel','single','zero','fraction'):
        start=len(x)
        for j in range(32):
            a=np.zeros((3,32),'f')
            a[:,16:20]=1
            grid=257 if group=='fraction' else 256
            # No pseudo-random generator. Four different modular ramps.
            for k in range(4):
                a[0,4+k]=(1+(j*7+k*31)%251)/grid
                a[1,4+k]=(1+(j*5+k*47)%251)/grid
                a[2,4+k]=(1+(j*3+k*19)%251)/grid
                a[2,24+k]=(1+(j*11+k*37)%251)/grid
            if group!='dense':
                for t in range(3):
                    for k in range(4):
                        a[t,k]=(j-16+k+2*t)/32
                        a[t,8+k]=(k-t-1)/4
                        a[t,12+k]=(k+j+t)%7/8
                        a[t,16+k]=(t+j+k)%2
                        a[t,20+k]=(t+k-2)/4
                        a[t,28+k]=(31-j+k+t)/64
                        if t<2:
                            a[t,24+k]=(k+t+1)/8
            if group=='cancel':
                a[1,4:8]=.75-a[0,4:8]/2
            if group=='single':
                a[2,24:28]*=np.eye(4,dtype='f')[j%4]
            if group=='zero':
                a[2,24:28]=0
            x.append(a)
        spans[group]=(start,len(x))
    x=np.stack(x)
    old=make()[0]
    check(len(set(r.tobytes() for r in np.concatenate((old,x))))==len(old)+len(x),'duplicate')
    y=target(x)
    check(np.all(abs(x)<=1) and np.all(x[:,:,4:8]>0) and np.all(x[:,:,12:20]>=0)
          and np.all(x[:,:,24:]>=0) and np.isin(x[:,:,16:20],[0,1]).all(),'valid')
    check(np.array_equal(y[:32],y[32:64]) and not y[64:96].any()
          and not y[128:160].any(),'designed controls')
    return x,y,spans


def frozen():
    verify()
    for row in (HERE/'FREEZE.sha256').read_text().splitlines():
        h,p=row.split('  ',1)
        check(sha(HERE/p)==h,'source '+p)


def generate(keys,out):
    frozen()
    x,y,spans=challenges()
    info=dict(script=sha(__file__),frozen=sha(HERE/'FREEZE.sha256'),numpy=np.__version__,
              inputs=digest(x),gains=digest(y),groups=spans,models=[])
    for size in SIZES:
        with TemporaryDirectory() as tmp:
            start=perf_counter()
            m=verified_model(size)
            native=Native(tmp)
            h,sizes=hidden(m,x,native)
            elapsed=perf_counter()-start
            ix=np.arange(0,len(x),7)
            ordinary=m.run(x[ix])[0][:,-1]
            err=float(abs(h[ix]-ordinary).max())
            check(err<1e-4,'regular path')
            with (keys/(size+'.npy')).open('xb') as f:
                np.save(f,h,allow_pickle=False)
            info['models'].append(dict(size=size,keys=digest(h),parent=digest(m.head),
              prefix=sizes,seconds=elapsed,native=native.report,regular_max=err,regular_n=len(ix)))
            print(size,elapsed,sizes,err,flush=True)
            del h,m,native
    info['peak_KiB']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    with out.open('x') as f:
        json.dump(info,f,indent=2,allow_nan=False)
        f.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('keys',type=Path)
    p.add_argument('output',type=Path)
    args=p.parse_args()
    generate(args.keys,args.output)
