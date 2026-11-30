"""Gradient concentration near a deterministic free-boundary crossing threshold."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile
import numpy as np
from scipy.integrate import quad
from scipy.special import erfcx, ndtr, expit

def cdf_grad(x,v,t,sigma):
    x=np.asarray(x);width=sigma*np.sqrt(t);k=v*t;width=np.asarray(width)
    z=(x-k)/width;u=(x+k)/width
    phi=np.exp(-.5*z*z)/np.sqrt(2*np.pi)
    mills=np.sqrt(np.pi/2)*erfcx(u/np.sqrt(2))
    p=np.where(x>0,ndtr(-z)+phi*mills,1.)
    gradient=np.where(x>0,phi/width*(2-2*k/width*mills),0.)
    return p,gradient

def synthetic(path):
    v,t=1.,1.;xstar=v*t;density=1/1.4;rows=[]
    for w in (.25,.1,.05,.02,.01,.005,.002,.001):
        def scaled(z):
            x=xstar+w*z
            return cdf_grad(x,v,t,w)[1]*w if .3<=x<=1.7 else 0
        # Integrate in moving coordinates so a narrow spike cannot fall between quadrature nodes.
        lower=max(-.7/w,-16);upper=min(.7/w,16)
        eg=density*quad(scaled,lower,upper,epsabs=1e-12)[0]
        eg2=density/w*quad(lambda z:scaled(z)**2,lower,upper,epsabs=1e-12)[0]
        cv=np.sqrt((eg2-eg*eg)/32)/eg
        rows.append(dict(width=w,mean=eg,variance=eg2-eg**2,second_moment_scaled=w*eg2,
                         scaled_limit=density/(2*np.sqrt(np.pi)),batch32_cv=cv))
    import mpmath as mp
    mp.mp.dps=90;errors=[]
    for w in (.3,.07,.01,.001):
        for k in (-2,-.25,0,.75,2.1):
            x=1+w*k;ww=mp.mpf(str(w));xx=mp.mpf(str(x))
            def oracle(a):
                return mp.erfc((a-1)/(ww*mp.sqrt(2)))/2+mp.exp(2*a/(ww**2))*mp.erfc((a+1)/(ww*mp.sqrt(2)))/2
            v0,d=cdf_grad(x,1,1,w);g=-mp.diff(oracle,xx)
            h=1e-4*w
            fd=(cdf_grad(x-h,1,1,w)[0]-cdf_grad(x+h,1,1,w)[0])/(2*h)
            errors.append(dict(w=w,z=k,cdf_error=abs(float(oracle(xx))-v0),relative_gradient=abs(float(g)-d)/float(g),
                            relative_centered=abs(float(g)-fd)/float(g)))
    (path/'quadrature.json').write_text(json.dumps(dict(uniform=rows,gradients=errors),indent=2)+'\n')
def speech(path,source,arc):
    sys.path.insert(0,str(source.resolve()));from compare import load_rows
    if sha256(arc.read_bytes()).hexdigest()!='3c8c83404289c49631605421830872be337d92d887e61798385aacbe9423010d':raise ValueError('archive')
    with ZipFile(arc) as archive:
        train=load_rows(archive,'Train_Arabic_Digit.txt',6600);test=load_rows(archive,'Test_Arabic_Digit.txt',2200)
    mu=train.mean(axis=(0,1))[0];sd=train.std(axis=(0,1))[0]
    out={}
    for split,data in [('source',train),('held',test)]:
        x=.01+.55*expit((data[:,7,0]-mu)/sd);rng=np.random.default_rng(93467)
        batches=rng.integers(len(x),size=(20000,32))
        rows=[]
        for w in (.1,.05,.02,.01,.005,.002,.001):
            p,g=cdf_grad(x,.25,1.,w);batch=g[batches].mean(1);mean=g.mean()
            weights=np.sort(g)[::-1];n80=int(np.searchsorted(np.cumsum(weights),.8*g.sum())+1)
            rows.append(dict(width=w,firing_mass=p.mean(),full_derivative=mean,batch32_relative_sd=batch.std()/mean,
               analytic_batch32_relative_sd=g.std()/np.sqrt(32)/mean,batch32_below_tenth=float((batch<.1*mean).mean()),
               central_count=int((abs(x-.25)<=w).sum()),points_for_80pct_derivative=n80,
               finite_population_effective_sample_fraction=float(g.sum()**2/(len(g)*(g@g)))))
        out[split]=dict(n=len(x),rows=rows)
    (path/'speech.json').write_text(json.dumps(out,indent=2)+'\n')
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('dest',type=Path);a.add_argument('source',type=Path);a.add_argument('archive',type=Path);p=a.parse_args()
    synthetic(p.dest);speech(p.dest,p.source,p.archive)
