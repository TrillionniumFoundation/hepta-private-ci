"""Finite-energy input response and causal inversion of the full-price first-passage neuron."""
import argparse
import json
from pathlib import Path

import numpy as np
from numpy.polynomial.legendre import leggauss
from scipy.integrate import quad
from scipy.special import ndtr,log_ndtr

import sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'retrieval'))
from paired import Boundary


MU=-.25;HALF=.5


def hit(z,b,t):
    sd=np.sqrt(t)
    return ndtr((-z-b*t)/sd)+np.exp(-2*b*z+log_ndtr((b*t-z)/sd))


def tangent(z,b,t):
    return -2*z*np.exp(-2*b*z+log_ndtr((b*t-z)/np.sqrt(t)))


def density(y,z,b,t):
    return np.exp(-.5*(y-z-b*t)**2/t)/np.sqrt(2*np.pi*t)*(-np.expm1(-2*z*y/t))


class Wave:
    def __init__(self,z,points=144):
        self.z=z
        a,w=leggauss(points);self.y=(a+1)*12;self.w=w*12

    def survivors(self,early):
        return self.w*density(self.y,self.z,MU+np.asarray(early)[...,None],HALF)

    def forward(self,early,late):
        first=hit(self.z,MU+np.asarray(early),HALF)
        second=first+(self.survivors(early)*hit(self.y,MU+np.asarray(late)[...,None],HALF)).sum(-1)
        return first,second

    def gradient(self):
        d=self.survivors(0.)
        g1=tangent(self.z,MU,HALF)+(d*(self.y-self.z-MU*HALF)*hit(self.y,MU,HALF)).sum()
        g2=(d*tangent(self.y,MU,HALF)).sum()
        return np.array([g1,g2])

    def inverse(self,first,both):
        def solve(target,fn):
            lo=np.full(target.shape,-20.);hi=np.full(target.shape,20.)
            assert np.all(fn(lo)>=target) and np.all(fn(hi)<=target)
            for _ in range(46):
                mid=(lo+hi)/2;high=fn(mid)>target
                lo=np.where(high,mid,lo);hi=np.where(high,hi,mid)
            return (lo+hi)/2
        early=solve(first,lambda u:hit(self.z,MU+u,HALF))
        surviving=self.survivors(early)
        late=solve(both-first,lambda u:(surviving*hit(self.y,MU+u[...,None],HALF)).sum(-1))
        return early,late


def bridge(z,u,v,seed):
    rng=np.random.default_rng(seed);n=2**20
    mid=z+(MU+u)*HALF+np.sqrt(HALF)*rng.normal(size=n)
    end=mid+(MU+v)*HALF+np.sqrt(HALF)*rng.normal(size=n)
    survival1=-np.expm1(-2*z*np.maximum(mid,0)/HALF)
    survival2=-np.expm1(-2*np.maximum(mid,0)*np.maximum(end,0)/HALF)
    conditional_hit=1-survival1*survival2
    return dict(n=n,rate=float(conditional_hit.mean()),standard_error=float(conditional_hit.std(ddof=1)/np.sqrt(n)))


def stimuli(data):
    d=np.load(data);idx=np.flatnonzero(d['partition']==2);waves=[]
    for i in idx:
        n=int(d['length'][i]);raw=np.c_[d['audio'][i,:n,:4],d['face'][i,:n,:4]].astype('f8')
        # A one-frame utterance supplies the same observation to each half.
        split=max(1,n//2)
        early=raw[:split].mean();late=raw[min(split,n-1):].mean()
        waves.append(.55*np.tanh([early,late]))
    return np.array(waves)


def run(prices,data,out):
    c=Boundary(json.loads(prices.read_bytes()));z=float(c.z(.35));w=Wave(z)
    base=float(hit(z,MU,1.));g=w.gradient();e=1e-5
    fd=np.array([(w.forward(e,0)[1]-w.forward(-e,0)[1])/(2*e),(w.forward(0,e)[1]-w.forward(0,-e)[1])/(2*e)])
    assert np.max(abs(fd-g))<2e-9
    assert abs(g.sum()-tangent(z,MU,1))<2e-12
    controlled=[]
    for u,v in [(-.75,.75),(0.,0.),(.75,-.75)]:
        h1,h2=w.forward(u,v)
        physical_integral=h1+quad(lambda y:density(y,z,MU+u,HALF)*hit(y,MU+v,HALF),0,20,epsabs=1e-13)[0]
        mc=bridge(z,u,v,81306)
        assert abs(h2-physical_integral)<1e-12
        assert abs(h2-mc['rate'])<5*mc['standard_error']
        controlled.append(dict(u=u,v=v,first=float(h1),both=float(h2),independent_quadrature=float(physical_integral),bridge=mc))
    uv=stimuli(data);u,v=uv.T;first,both=w.forward(u,v);_,reversed_=w.forward(v,u)
    exact=w.inverse(first,both);constant=hit(z,MU+(u+v)/2,1.)
    linear=base+g[0]*u+g[1]*v
    q=.5*(u*u+v*v)
    bound=np.sqrt(base*(1-base)*(np.expm1(q)-q))
    assert np.all(abs(both-linear)<=bound+1e-13)
    same,worse=abs(both-constant),abs(both-linear)
    fine=Wave(z,224).forward(u,v)
    draw=np.random.default_rng(81306);selected=np.rint(np.linspace(0,len(u)-1,64)).astype(int)
    noise={}
    for n in (64,512,4096):
        f=np.tile(first[selected],16);b=np.tile(both[selected],16)
        t1=draw.binomial(n,f);t2=draw.binomial(n-t1,(b-f)/(1-f))
        zero=(t1==0)|(t2==0)|((t1+t2)==n)
        fh=(t1+.5)/(n+1.5);bh=(t1+t2+1.)/(n+1.5)
        ah,ch=w.inverse(fh,bh)
        noise[str(n)]=dict(cases=len(f),unconstrained_MLE_needs_infinite_force=float(np.mean(zero)),
            early_drive_MAE=float(np.mean(abs(ah-np.tile(u[selected],16)))),
            late_drive_MAE=float(np.mean(abs(ch-np.tile(v[selected],16)))),
            required_hit_curve_max_fit_error=float(max(abs(w.forward(ah,ch)[0]-fh).max(),abs(w.forward(ah,ch)[1]-bh).max())))
    report=dict(z=z,base=base,analytic_two_slot_gradient=g.tolist(),fd_gradient=fd.tolist(),controlled=controlled,real=dict(
        held_inputs=len(uv),wave_range=[uv.min(),uv.max()],reset_law='fixed initial coordinate, first hit in two temporal bins',
        exact_recovery_max_error=float(max(np.max(abs(exact[0]-u)),np.max(abs(exact[1]-v)))),
        same_integral_time_reversal_abs_probability_change_avg=float(np.mean(abs(both-reversed_))),
        same_integral_time_reversal_abs_probability_change_max=float(np.max(abs(both-reversed_))),
        constant_average_drive_MAE=float(same.mean()),constant_average_drive_max=float(same.max()),
        functional_linear_MAE=float(worse.mean()),functional_linear_max=float(worse.max()),largest_remainder_bound=float(bound.max()),
        max_observed_fraction_of_pointwise_bound=float(np.max(worse/np.maximum(bound,1e-20))),
        larger_spatial_rule_disagreement=float(max(np.max(abs(a-b)) for a,b in zip((first,both),fine)))),finite_counts=noise)
    out.mkdir(parents=True,exist_ok=True);(out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    np.savez_compressed(out/'wave_scores.npz',u=u,v=v,first=first,both=both,reversed=reversed_,constant=constant,linear=linear)
    print(json.dumps(report),flush=True)


if __name__=='__main__':
    a=argparse.ArgumentParser()
    for k in ['prices','data','out']:a.add_argument(k,type=Path)
    run(**vars(a.parse_args()))
