"""Independent pair is a draw. Scenario and latent labels never enter the inference API."""
from pathlib import Path
import json,hashlib
import numpy as np
from hcsn.clock_organ_20261230.qualify import scenarios

def sha(raw):return hashlib.sha256(raw).hexdigest()
def save(d,k,obj):
    b=(json.dumps(obj,indent=1,sort_keys=True,allow_nan=False)+'\n').encode()
    with (d/k).open('xb')as f:f.write(b)
    print(k,sha(b),flush=True)
def draw(rng,count,*,fixed=None):
    # Uniform independent scenario, conditionally independent noise, paired sign flip.
    spec=scenarios()
    if len(spec)!=24:raise ValueError('profile')
    ix=rng.integers(len(spec),size=count)if fixed is None else np.full(count,fixed,dtype=int)
    dur=np.array([z['n']for z in spec])[ix]
    p=np.array([z['p']for z in spec])[ix,None]
    h=np.array([z['hazard']for z in spec])[ix,None]
    kind=np.array([z['kind']for z in spec])[ix,None]
    t=np.arange(96)[None,:];end=(t>=dur[:,None]//2)
    switch=np.where((kind=='hazard_shift')&end,.25,h)
    quality=np.where((kind=='reliability_shift')&end,.6,p)
    a=rng.random((count,96));c=rng.random((count,96))
    changes=np.where(kind=='forced_switch',t==3*dur[:,None]//4,a<switch)
    changes[:,0]=False
    target=1-2*(np.cumsum(changes,axis=1,dtype='i2')%2)
    signal=np.where(c<quality,target,-target)
    signal[t>=dur[:,None]]=0
    return ix,signal.astype('i1'),dur,target[np.arange(count),dur-1].astype('i1')
def rows(data,n):
    # Group only for execution. The model only gets a matrix of unpadded binary observations.
    ix,x,d,t=data
    match=np.flatnonzero(d==n)
    v=x[match,:n]
    return match,np.stack((v,-v),axis=1).reshape(-1,n)
