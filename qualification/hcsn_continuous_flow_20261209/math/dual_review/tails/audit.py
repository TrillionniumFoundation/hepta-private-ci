"""Independent 80-digit roots, direct displacement and likelihood-score integration."""
import os
os.sched_setaffinity(0,{0})
from pathlib import Path
import numpy as np,mpmath as mp,json,sys
from scipy.special import roots_legendre
from ..check import read,sha,oracle
here=Path(__file__).resolve().parent
def evaluate():
    p=read(here/'RESULT.json')
    pin=here/'SOURCE_MANIFEST.json'
    assert p['source']==sha(pin)
    for name,h in read(pin)['files'].items():assert sha(here.parent.parent/name)==h
    o=oracle()
    alpha=o.gamma
    c0=mp.mpf('-.01')
    low=o.cost(mp.mpf('-.004'),'stationary')
    width=o.cost(mp.mpf('-.016'),'stationary')-low
    raw=(o.cost(c0,'stationary')-low)/width
    u=mp.mpf('.25')*3/(mp.mpf('3.073292719238651')*mp.mpf('7.105173036860523'))
    v=mp.mpf('.3125')
    bias=mp.log(raw/(1-raw))-u*o.boundary_value(c0)+v
    base=o.b*mp.exp(c0)
    def displacement(x,b):
        E=o.extension(x)
        def equilibrium(c):
            d=x-c
            price=o.cost(c,'stationary')
            U=E+o.derivative(c)*mp.exp(-alpha*d)/alpha
            P=(b*mp.exp(-alpha*d)-alpha*mp.exp(-b*d))/(b-alpha)
            return (price-low)/width-mp.sigmoid(bias+u*U-v*P)
        root=mp.findroot(equilibrium,[c0,c0-mp.mpf('.000001')],tol=mp.mpf('1e-60'))
        return -base*mp.expm1(root-c0)
    nodes,weight=roots_legendre(96)
    pairs=list(zip(55*(1+nodes),55*weight))
    output=dict(source=sha(here/'RESULT.json'),script=sha(Path(__file__)),cases={})
    for t in p['cases']:
        k=t['k']
        if k not in (20,40,80,160):continue
        eps=mp.mpf('.02')/k
        h=mp.mpf('1e-8')
        G=dx=db=mp.mpf(0)
        for z,w in pairs:
            z=mp.mpf(float(z))
            w=mp.mpf(float(w))*mp.exp(-z-z*z/(2*k*k))/k
            x=c0+eps*z/k
            assert x<0
            val=displacement(x,mp.mpf(6))
            beta_derivative=(displacement(x,6+h)-displacement(x,6-h))/(2*h)
            G+=w*val
            dx+=w*(k+z/k)*val/eps
            db+=w*beta_derivative
        difference={key:float(abs(t['scaled_reference'][key]/value-1)) for key,value in [('1',dx),('2',db),('G',G)]}
        print(k,difference,flush=True)
        output['cases'][str(k)]=difference
    return output
if __name__=='__main__':
    out=Path(sys.argv[1]) if len(sys.argv)>1 else here/'AUDIT.json'
    r=evaluate()
    with out.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)

