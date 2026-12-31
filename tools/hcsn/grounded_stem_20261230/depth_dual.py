"""Exact dyadic dual witnesses for the fixed finite IIR banks, independent of readout fit."""
from fractions import Fraction as R
import numpy as np
import json,sys
from depth_compare import theta

def certify(z,a,b):
    # z is ordered by age. The present (age 0) has coefficient 0 even with a direct skip.
    D=2**54
    if len(z)!=113 or z[12]!=D or z[0]!=0 or max(map(abs,z))>D:
        raise ValueError('dual box')
    resid=[]
    for u,v in zip(a,b,strict=True):
        u,v=R.from_float(float(u)),R.from_float(float(v))
        y=R(0)
        for t in reversed(z):
            y=y*u+t
        resid.append(abs(y*v/D))
    r=max(resid)
    if r>=R(1,10**14):
        raise ValueError('certificate')
    return dict(bound='1e-14',observed=float(r),peak=resid.index(r))

def solve(precision,dt,prior=None):
    law=theta.from_tolerance(.01)
    d=law.rates*dt
    a=np.exp(-d).astype(precision)
    b=(-np.expm1(-d)).astype(precision)
    h=(a.astype(float)[None,:]**np.arange(1,113)[:,None])*b
    if prior is None:
        u=np.linalg.svd(h,full_matrices=False)[0][:,:16]
        z=np.eye(112)[11]-u@u[11]
        z=[0]+np.rint(2.**54*z/z[11]).astype(np.int64).tolist()
    else:
        z=prior['dyadic']
    proof=certify(z,a,b)
    return dict(dt=dt,dtype=np.dtype(precision).name,dyadic=z,
         decay=[float(k).hex() for k in a],gain=[float(k).hex() for k in b],**proof)

def audit(records):
    # Verify the supplied rational witness without requiring the original SVD.
    if len(records)!=6:
        raise ValueError('scope')
    for item,(precision,dt) in zip(records,[(t,d) for t in (np.float64,np.float32) for d in (.125,1.,8.)],strict=True):
        if item!=solve(precision,dt,item):
            raise ValueError('changed inputs')
        z=item['dyadic'].copy()
        z[1]=2**54
        try:
            certify(z,list(map(float.fromhex,item['decay'])),list(map(float.fromhex,item['gain'])))
        except ValueError as e:
            if str(e)!='certificate':
                raise
        else:
            raise ValueError('damaged dual')
    return True

if __name__=='__main__':
    if len(sys.argv)==1:
        items=[solve(t,d) for t in (np.float64,np.float32) for d in (.125,1.,8.)]
        audit(items)
        print(json.dumps(items,sort_keys=True))
    else:
        with open(sys.argv[1]) as f:
            print(audit(json.load(f)))
