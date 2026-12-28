"""Compare every output of the standalone A-contract HIA learner with FP64."""
import argparse
import json
from pathlib import Path
from time import perf_counter,thread_time

import numpy as np
from scipy.special import expit

import flow
from native_hia2.adapter import flat,fixed
from native_hia2.benchmark import digest
from native_hia2.memory import load,task,POINTS,diagnostics
from .model import reference_kernel,ROOT,Q


def reference(seed,kernel):
    x,y=task()
    p=flow.init('hx',1,2,1,np.random.default_rng(seed))
    velocity={k:np.zeros_like(v) for k,v in p.items()}
    out={}
    for step in range(257):
        if step in POINTS:
            z=flow.run('hx',p,x,kernel=kernel)[0][:,0]
            out[step]=(z,flat(p),flat(velocity))
        if step==256:
            break
        i=5*step%8
        z=flow.run('hx',p,x[i:i+1],kernel=kernel)[0]
        grads=flow.run('hx',p,x[i:i+1],expit(z)-y[i],kernel=kernel)[2]
        for k in p:
            velocity[k]=.7*velocity[k]+grads[k]
            p[k]-=.03*velocity[k]
    return out


def run(folder):
    images=json.loads((ROOT/'build.json').read_text())['images']
    exe=load(folder,'loop',images)
    plain=load(folder,'unscaled',images)
    kernel=reference_kernel()
    _,y=task()
    runs=[]
    for seed in range(3):
        ref=reference(seed,kernel)
        init=fixed(ref[0][1])
        raw_error=diagnostics(plain(256,0,*init))
        trace=[]
        for step in POINTS:
            start,clock=perf_counter(),thread_time()
            vals=np.array([exe(step,j,*init) for j in range(42)])
            elapsed,cpu=perf_counter()-start,thread_time()-clock
            if any(diagnostics(v) for v in vals):
                raise ValueError('outside admissible pair range')
            z,w,v=vals[:16]/Q,vals[16:29]/Q,vals[29:]*8/Q
            z0,w0,v0=ref[step]
            if not step:
                np.testing.assert_array_equal(vals[16:29],init)
            right=(z>0)==y
            trace.append(dict(steps=step,hash=digest(vals),wall_42=elapsed,cpu_42=cpu,
                              train_correct=int(right[:8].sum()),heldout_correct=int(right[8:].sum()),
                              heldout_ce=float(np.logaddexp(0,(1-2*y[8:])*z[8:]).mean()),
                              logit_max=float(abs(z-z0).max()),weight_max=float(abs(w-w0).max()),
                              velocity_max=float(abs(v-v0).max()),changed=int(((z>0)!=(z0>0)).sum())))
        runs.append(dict(seed=seed,unscaled_failure=raw_error,trace=trace))
        print(seed,raw_error,trace[-1],flush=True)
    return dict(loop_sha256=images['loop']['artifact_sha256'],runs=runs)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('images',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    args.output.write_text(json.dumps(run(args.images),allow_nan=False,indent=2)+'\n')
