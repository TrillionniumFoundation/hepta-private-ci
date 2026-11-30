"""Compile a linear-moving nominal default wall against an exactly repriced coupon and bond."""
import argparse
from dataclasses import replace
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import numpy as np
from scipy.integrate import quad
from scipy.special import ndtr
from scipy.stats import norm

NODES=np.array([.04,.12,.25,.45,.80]);EDGE=(NODES[:-1]+NODES[1:])/2
SIGMA,NU,RHO,DT=.23,.2,.25,.25
A=np.hypot(RHO*SIGMA-NU,SIGMA*np.sqrt(1-RHO**2))
DRIFT=.08-.02-.015+(NU**2-SIGMA**2)/2;S=SIGMA*np.sqrt((1-RHO**2)*DT)
GRID=np.linspace(-.025,.025,33);SPACING=GRID[1]-GRID[0]


def moving(old,new,extra=0.):
    x=NODES[:,None]-old;m=NODES[:,None]-new+DRIFT*DT+extra;k=2*x/(A*A*DT)
    left=np.r_[0.,EDGE-new];right=np.r_[EDGE-new,np.inf]
    def interval(q):
        low=(left-q)/S;high=(right-q)/S
        return np.where(low>=0,ndtr(-low)-ndtr(-high),ndtr(high)-ndtr(low))
    alive=interval(m)-np.exp(-k*m+.5*(k*S)**2)*interval(m-k*S**2)
    K=np.zeros((6,6));K[:5,:5]=alive;K[:5,5]=1-alive.sum(1);K[5,2]=1
    return K


def main(q):
    spec=importlib.util.spec_from_file_location('moving_native_engine',q.pricer);m=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=m;spec.loader.exec_module(m)
    p=m.Contract(r=.065,payout=.02,sigma=A);base=m.Prices(p)
    slope=m.Prices(replace(p,coupon=p.coupon+1.)).boundary-base.boundary
    scale=np.array([max(base.equity(x) for x in NODES),max(base.credit_loss(x) for x in NODES)])
    def quotes(wall):
        b=base.boundary*np.exp(wall);c=p.coupon+(b-base.boundary)/slope
        pr=m.Prices(replace(p,coupon=c));assert abs(pr.boundary-b)<1e-10 and c>0
        F=np.zeros((6,3));F[:5,:2]=np.array([[pr.equity(t),pr.credit_loss(t)] for t in NODES-wall])/scale;F[5,2]=1
        return F
    def geom(wall):
        t=(NODES-wall)/NODES[-1];F=np.zeros((6,3));F[:5,:2]=np.c_[t,t*t];F[5,2]=1
        return F
    K=np.array([[moving(a,b) for b in GRID] for a in GRID]);Dr=np.array([moving(0.,0.,-b) for b in GRID])
    F=np.array([quotes(t) for t in GRID]);G=np.array([geom(t) for t in GRID])
    maxk=0.;maxf=0.;quaderr=0.;rng=np.random.default_rng(81306)
    for i in range(256):
        a,b=rng.uniform(-.025,.025,2);ia,ib=np.minimum(np.floor((np.array([a,b])+.025)/SPACING).astype(int),31)
        u=(a-GRID[ia])/SPACING;v=(b-GRID[ib])/SPACING
        kk=(1-u)*((1-v)*K[ia,ib]+v*K[ia,ib+1])+u*((1-v)*K[ia+1,ib]+v*K[ia+1,ib+1])
        ff=(1-v)*F[ib]+v*F[ib+1];exact=moving(a,b)
        maxk=max(maxk,np.max(abs(exact-kk)));maxf=max(maxf,np.max(abs(quotes(b)-ff)))
        if i<8:
            s=i%5;x=NODES[s]-a;mean=NODES[s]-b+DRIFT*DT
            fn=lambda y:np.exp(-.5*((y-mean)/S)**2)/(np.sqrt(2*np.pi)*S)*(-np.expm1(-2*x*y/(A*A*DT)))
            bins=np.r_[0.,EDGE-b,np.inf]
            ref=[quad(fn,lo,hi,epsabs=1e-13)[0] for lo,hi in zip(bins[:-1],bins[1:])]
            quaderr=max(quaderr,np.max(abs(exact[s,:5]-ref)))
    assert np.max(abs(K.sum(-1)-1))<2e-14 and K.min()>-1e-13 and quaderr<1e-10
    z=np.load(q.panels)
    np.savez_compressed(q.out,K=K,drift=Dr,native=F,geometry=G,grid=GRID,nodes=NODES,B=base.boundary,C=p.coupon,bC=slope,principal=p.principal,
                        train_speaker=z['train_speaker'],train_ids=z['train_ids'],test_ids=z['test_ids'])
    j={'wall_nodes':len(GRID),'min_transition':float(K.min()),'max_row_sum_error':float(abs(K.sum(-1)-1).max()),
       'max_tested_kernel_interpolation_error':maxk,'max_tested_quote_interpolation_error':maxf,'quadrature_error':quaderr,'B0':base.boundary,
       'dB_dC':slope,'pricer_sha256':hashlib.sha256(q.pricer.read_bytes()).hexdigest(),'output_sha256':hashlib.sha256(q.out.read_bytes()).hexdigest()}
    q.out.with_suffix('.json').write_text(json.dumps(j,indent=2)+'\n');print(j)

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('pricer',type=Path);a.add_argument('panels',type=Path);a.add_argument('out',type=Path);main(a.parse_args())
