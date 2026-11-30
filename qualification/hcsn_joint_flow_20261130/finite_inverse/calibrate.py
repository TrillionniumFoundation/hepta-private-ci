"""Learn a conditional inverse-rate table from its binomial sampling law."""
import argparse
import json
from pathlib import Path
import sys
from time import perf_counter
import numpy as np
from scipy.linalg import solve
from scipy.special import ndtri
from scipy.stats import binom

def table(m,n,interval,method):
    z,w=np.polynomial.legendre.leggauss(320);w=w/2
    lo,hi=interval;p=(lo+hi)/2+(hi-lo)*z/2
    b=binom.pmf(np.arange(m+1)[None,:],m,p[:,None])
    g=-ndtri(p/2);prior=b.T@w;root=np.sqrt(prior)
    if method=='bayes':return (b.T@(w*g))/prior
    normalized=b/root
    lhs=(1-1/n)*((normalized.T*w)@normalized)+np.eye(m+1)/n
    rhs=normalized.T@(w*g)
    return solve(lhs,rhs,assume_a='pos')/root

def calibration(m,t,interval):
    p=np.linspace(*interval,2001);b=binom.pmf(np.arange(m+1)[None,:],m,p[:,None])
    truth=-ndtri(p/2);est=b@t;variance=np.maximum((b@(t*t))-est*est,0)
    return dict(mean_bias2=float(np.mean((est-truth)**2)),max_abs_bias=float(abs(est-truth).max()),
                mean_variance=float(variance.mean()),max_variance=float(variance.max()),
                min_table=float(t.min()),max_table=float(t.max()))

def run(src,dest):
    sys.path.insert(0,str(src));import study
    out={};summ={}
    for n in (2048,32768):
        for m in (1,4,16,64,256):
            key=f'{n}-{m}';summ[key]={};out[key]={}
            options={'half':-ndtri((np.arange(m+1)+.5)/(2*(m+1))),
                'bayes':table(m,n,(.015,.8),'bayes'),'balanced':table(m,n,(.015,.8),'balanced'),
                'misspecified':table(m,n,(.2,.6),'balanced')}
            for name,v in options.items():summ[key][name]=calibration(m,v,(.015,.8))
            for seed in (71,137,263):
                x=np.random.default_rng(1171*seed+n).normal(size=(n,study.DIM))
                true=study.prob(x,study.TEACHER,study.MIX,study.BIAS)
                counts=np.random.default_rng(97069*seed+m).binomial(m,true)
                held=np.random.default_rng(4124*seed).normal(size=(6000,study.DIM))
                observations={}
                for name,v in options.items():
                    u=v[counts];t=perf_counter()
                    try:w,gap,eig=study.direction_moments(x,u,np.full(n,1/n))
                    except ArithmeticError as error:observations[name]={'error':str(error)};continue
                    feat,_=study.hidden(x,w);h=np.column_stack((feat,np.ones(n)))
                    resolved=study.lsq_linear(h,u,bounds=(1e-6,np.inf)).x
                    elapsed=perf_counter()-t
                    observations[name]=dict(**study.metrics(held,w,resolved[:-1],resolved[-1]),
                        n_below_zero=int(sum(u<0)),seconds=elapsed)
                out[key][seed]=observations
            print(key,flush=True)
    (dest/'results.json').write_text(json.dumps(out,indent=2)+'\n')
    (dest/'calibration.json').write_text(json.dumps(summ,indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('output',type=Path);a=p.parse_args();run(a.source.resolve(),a.output)
