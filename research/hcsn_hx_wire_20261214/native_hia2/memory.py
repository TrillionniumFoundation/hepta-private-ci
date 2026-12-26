"""Replay all output projections from the pure-HIA two-cell learner."""
import argparse
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter,thread_time

import numpy as np
from scipy.special import expit
import flow
from .adapter import flat,fixed
from .generate import ROOT,Q

POINTS=(0,1,16,64,128,256)
FAILURE=-(1<<60)


def task():
    codes=np.arange(16)
    bits=(codes[:,None] >> np.arange(4)) & 1
    bits[:,3]^=bits[:,1]^bits[:,2]
    return (2.*bits-1)[:,:,None],bits[:,0]


def reference(seed):
    x,y=task()
    p=flow.init('hx',1,2,1,np.random.default_rng(seed))
    velocity={k:np.zeros_like(v) for k,v in p.items()}
    out={}
    for step in range(257):
        if step in POINTS:
            z=flow.run('hx',p,x)[0][:,0]
            out[step]=(z,flat(p),flat(velocity))
        if step==256:
            break
        i=5*step%8
        z=flow.run('hx',p,x[i:i+1])[0]
        grads=flow.run('hx',p,x[i:i+1],expit(z)-y[i])[2]
        for k in p:
            velocity[k]=.7*velocity[k]+grads[k]
            p[k]-=.03*velocity[k]
    return out


def load(folder,name,records):
    image=folder/(name+'.so')
    if sha256(image.read_bytes()).hexdigest()!=records[name]['artifact_sha256']:
        raise ValueError('unrecognized shared object')
    train=ct.CDLL(str(image.resolve())).hx2_train
    train.argtypes=[ct.c_int64]*15
    train.restype=ct.c_int64
    return train


def diagnostics(value):
    if value>FAILURE+25699:
        return None
    step,code=divmod(value-FAILURE,100)
    if code<1 or code>45:
        raise ValueError('invalid failure')
    if code<=24:
        category=('call','panic','state')[(code-1)%3]
    elif code<=32:
        category='adjoint'
    else:
        category='optimizer'
    return {'step_zero_based':step,'first_pair_one_based':code,'category':category}


def run(folder):
    records=json.loads((ROOT/'build.json').read_text())
    scaled=load(folder,'loop',records)
    unscaled=load(folder,'unscaled',records)
    _,labels=task()
    runs=[]
    for seed in (0,1,2):
        ref=reference(seed)
        init=fixed(ref[0][1])
        failure=diagnostics(unscaled(256,0,*init))
        trace=[]
        for step in POINTS:
            # This is one independent training invocation for each projection.
            start,tcpu=perf_counter(),thread_time()
            raw=np.asarray([scaled(step,j,*init) for j in range(42)],dtype=np.int64)
            elapsed,ctotal=perf_counter()-start,thread_time()-tcpu
            if any(diagnostics(x) for x in raw):
                raise OverflowError('packed range exceeded')
            z,w,v=raw[:16]/Q,raw[16:29]/Q,raw[29:]*8/Q
            z0,w0,v0=ref[step]
            if not step:
                np.testing.assert_array_equal(raw[16:29],init)
            pred=np.int64(z>0)
            trace.append(dict(steps=step,hash=sha256(raw.astype('<i8').tobytes()).hexdigest(),
                        train_correct=int(np.sum(pred[:8]==labels[:8])),
                        heldout_correct=int(np.sum(pred[8:]==labels[8:])),
                        train_ce=float(np.logaddexp(0,(1-2*labels[:8])*z[:8]).mean()),
                        heldout_ce=float(np.logaddexp(0,(1-2*labels[8:])*z[8:]).mean()),
                        max_logit_diff=float(abs(z-z0).max()),max_weight_diff=float(abs(w-w0).max()),
                        max_unscaled_velocity_diff=float(abs(v-v0).max()),
                        prediction_changes=int(np.sum(pred!=(z0>0))),
                        wall_seconds_42_calls=elapsed,cpu_seconds_42_calls=ctotal))
        print(seed,failure,trace[-1],flush=True)
        runs.append(dict(seed=seed,unscaled_failure=failure,trace=trace))
    return dict(program_sha256=records['loop']['artifact_sha256'],runs=runs)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('images',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    cfg=parser.parse_args()
    cfg.output.write_text(json.dumps(run(cfg.images),indent=2,allow_nan=False)+'\n')
