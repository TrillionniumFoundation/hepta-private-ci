"""Direct spectral weights from development class averages. No raw voice, pitch or phase is stored."""
import numpy as np
import json,hashlib
from grid_catalog import Catalog
RATE=16000
N=512
M=40
K=16
EDGES=700*np.expm1(np.linspace(0.,np.log1p(8000./700),M+2))
FREQ=np.arange(257)*RATE/N
FILTERS=np.array([np.maximum(0.,np.minimum((FREQ-a)/(b-a),(c-FREQ)/(c-b)))for a,b,c in zip(EDGES,EDGES[1:],EDGES[2:])])
FILTERS/=FILTERS.sum(1,keepdims=True)
def envelope(x,a,b):
    c=np.rint((a+(b-a)*(np.arange(K)+.5)/K)*RATE).astype(int)
    y=x-np.mean(x)
    win=np.hanning(400)
    h=np.lib.stride_tricks.sliding_window_view(np.pad(y,200),400)[c]
    spectrum=np.fft.rfft(h*win,n=N,axis=1)
    p=(abs(spectrum)**2)@FILTERS.T
    q=np.log(np.maximum(p/p.max(),1e-9))
    l=abs(spectrum)
    # Harmonic/aperiodic mixing from normalized lag correlation strength, not the lag itself.
    auto=np.fft.irfft(abs(spectrum)**2,n=N,axis=1)
    periodic=np.max(auto[:,44:189],axis=1)/np.maximum(auto[:,0],1e-16)
    return np.column_stack((q,periodic))
def field(src):
    tab=Catalog(src,'dev',False);groups=[[]for _ in range(4)]
    try:
        for (who,p,y),flag,info in tab.cases():
            if who%5!=4 or not info:continue
            t=tab.read(info)
            if t is not None:groups[y].append(envelope(*t))
    finally:tab.close()
    r=np.array([np.mean(v,axis=0)for v in groups],dtype='<f4')
    assert np.isfinite(r).all() and r.shape==(4,K,M+1)
    return r,list(map(len,groups))
