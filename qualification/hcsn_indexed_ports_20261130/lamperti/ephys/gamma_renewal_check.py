"""Check persistent reset counts, observation posterior, semigroup and near-wall numerical fallback."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.integrate import quad
from scipy.special import log_ndtr
import torch
from gamma_renewal import PrecisionPosterior,reset_tail,torch_reset_tail


def montecarlo(d0,dr,m,b,k,T,r,seed):
    N=200000;rg=np.random.default_rng(seed);w=rg.gamma(k,1/b,N);time=np.zeros(N);rows=[]
    for n in range(1,7):
        d=d0 if n==1 else dr
        if m==0:tau=w*d*d/rg.standard_normal(N)**2
        else:
            tau=rg.wald(d/abs(m),w*d*d,size=N)
            if m>0:tau=np.where(rg.random(N)<np.exp(-2*w*m*d),tau,np.inf)
        time+=tau+(r if n>1 else 0)
        mc=float(np.mean(time<=T));ex=reset_tail(n,d0,dr,m,b,k,T,r)
        se=np.sqrt(ex*(1-ex)/N)
        assert abs(mc-ex)<5*se+1/N
        rows.append(dict(n=n,analytic=ex,simulated=mc,standard_error=se))
    return rows


def check_two_steps():
    prior=PrecisionPosterior(1.4765,1.4);d,m=.65,-.25;t1,t2=.55,.75;y=.78
    def joint(v):
        post=prior.after_alive(d,v,m,t1)
        return np.exp(prior.log_alive_density(d,v,m,t1)+post.log_alive_density(v,y,m,t2))
    pair=quad(joint,0,np.inf,epsabs=2e-12,epsrel=2e-10)[0]
    direct=np.exp(prior.log_alive_density(d,y,m,t1+t2))
    def next_hit(v):
        return np.exp(prior.log_alive_density(d,v,m,t1))*prior.after_alive(d,v,m,t1).probability(v,m,t2)
    q=quad(next_hit,0,np.inf,epsabs=2e-12,epsrel=2e-10)[0]
    inc=prior.probability(d,m,t1+t2)-prior.probability(d,m,t1)
    # Posterior of precision after the timestamp of the first firing; fixed refractory separates pulses.
    def twice(t):
        if t==0:return 0.
        rest=t1+t2-t-.08
        return np.exp(prior.log_hit_density(d,m,t))*prior.after_hit(d,m,t).probability(.32,m,rest)
    two=quad(twice,0,t1+t2-.08,epsabs=2e-11,epsrel=2e-9)[0]
    closed=reset_tail(2,d,.32,m,prior.rate,prior.shape,t1+t2,.08)
    tough=PrecisionPosterior(4.,2.,tuple([.0001,.0003,.0002]*6))
    logz=tough.log_normalizer()
    assert np.isfinite(logz) and 0<tough.probability(.5,m,1)<1
    return dict(surviving_endpoint_error=abs(pair-direct),next_hit_increment_error=abs(q-inc),
                reset_posterior_convolution_error=abs(two-closed),near_wall_log_normalizer=float(logz))


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,required=True);a=ap.parse_args()
    cases=[montecarlo(.6,.3,m,1.4,1.4765,1.3,.08,813251+i) for i,m in enumerate([-.3,0,.35])]
    integrals=check_two_steps();assert max(integrals[k] for k in integrals if k.endswith('error'))<2e-8
    args=[torch.tensor(x,dtype=torch.float64,requires_grad=True) for x in (.6,.3,-.3,1.4,1.4765,1.3,.08)]
    grad=bool(torch.autograd.gradcheck(lambda *q:torch_reset_tail(3,*q),args,eps=2e-6,atol=2e-6,rtol=3e-5))
    a.output.write_text(json.dumps(dict(montecarlo=cases,integrals=integrals,torch_count_gradcheck=grad),
                                   separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
