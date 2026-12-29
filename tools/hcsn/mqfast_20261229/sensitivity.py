"""Perturb the miss calibration in the exhaustive physical equations, never in the indexed path."""
import numpy as np

from .sparse import F,decode
from .extract import CLOCK,renewal,stable,check


def envelope():
    val,state=stable()
    # Include all 49 ideal Hamming responses. Probe both sides of the plateau.
    x=np.unique(np.concatenate([24-48*np.arange(49),np.arange(-2400,-20+.01,.25),
                                np.arange(20,32.1,.125)])).astype(F)
    v,s=renewal(x[None,None],np.full((1,1,len(x)),CLOCK,F))
    bit=(x>0).astype(np.int8)
    check(np.array_equal(v[0,0],val[bit]) and np.array_equal(s[:,0],state[:,bit]),
          'unreliable plateau')
    u=2**-24
    # Conservative bound for a D-dimensional binary32 reduction (D <= 2560).
    gamma=2560*u/(1-2560*u)
    epsilon=.0006
    residual_error=5e-7
    high=24*((48-32*residual_error)-47-48*epsilon)
    low=24*((46+32*residual_error)-47+48*epsilon)
    absent=24*(16*np.sqrt(705/607)*(1+epsilon)-47)
    return dict(points=len(x),clock=float(CLOCK),zero_value=float(val[0]),
                peak_value=float(val[1]),gamma_2560=gamma,assumed_ceiling=epsilon,
                assumed_residual_error=residual_error,high_lower=high,low_upper=low,
                missing_upper=float(absent))


def sensitivity(kernel,queries):
    sample=[queries[i] for i in np.linspace(0,len(queries)-1,48,dtype=int)]
    base=kernel.run(sample)
    hidden,_=kernel.run(sample,trace=True)
    signal=np.array([[[-24,24]]],F)
    up=float(np.spacing(CLOCK))
    fp16=float(np.float16(CLOCK))-float(CLOCK)
    tests=[('minus_ulp',-up),('plus_ulp',up),('plus_2^-20',2**-20),
           ('minus_2^-16',-2**-16),('plus_2^-16',2**-16),('fp16_clock',fp16),
           ('minus_2^-10',-2**-10),('plus_2^-10',2**-10)]
    results=[]
    for label,delta in tests:
        shifted=np.float32(CLOCK+np.float32(delta))
        value,_=renewal(signal,np.full_like(signal,shifted))
        full,detail=kernel.scan(sample,perturb=delta,strict=False)
        paths=decode(full,sample)
        changed=sum(a!=b for a,b in zip(paths,base))
        shorter=sum(len(a)<len(b) for a,b in zip(paths,base))
        wrong=sum(any(x!=y for x,y in zip(a,b)) for a,b in zip(paths,base))
        results.append(dict(shift=label,delta=float(shifted-CLOCK),miss_response=float(value[0,0,0]),
                            altered_paths=changed,shorter=shorter,changed_shared_prefix=wrong,
                            max_hidden_delta=float(np.max(np.abs(full-hidden)))))
    return dict(n=len(sample),baseline_complete=sum(len(a)==len(b[1]) for a,b in zip(base,sample)),
                shifts=results)
