"""Full rollover price gradients with an exactly reducible state-dependent diffusion."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np
from scipy.integrate import quad
from scipy.special import ndtr,log_ndtr
from scipy.stats import norm


def load_pricer(path):
    spec=importlib.util.spec_from_file_location('hx_lamperti_pricer',path)
    mod=importlib.util.module_from_spec(spec);sys.modules[spec.name]=mod;spec.loader.exec_module(mod)
    return mod.Prices(mod.Contract())


class RolloverCell:
    def __init__(self,pricer,noise=.22,equity_gain=.025,put_gain=.018,drift=-.25):
        if noise<=0 or equity_gain<0 or put_gain<0:
            raise ValueError('requires positive base noise and nonnegative gains')
        self.pricer=pricer
        self.noise,self.equity_gain,self.put_gain,self.drift=noise,equity_gain,put_gain,drift

    def price(self,x):
        if x<0:
            raise ValueError('active asset margin must be nonnegative')
        logmargin=np.log1p(x)
        return self.pricer.equity(logmargin)/self.pricer.boundary,np.exp(-self.pricer.gamma*logmargin)/self.pricer.gamma

    def variance(self,x):
        e,p=self.price(x)
        return self.noise**2+4*(self.equity_gain*e+self.put_gain*p)

    def coordinate(self,x):
        return quad(lambda u:1/np.sqrt(self.variance(u)),0,x,epsabs=2.e-13,epsrel=2.e-13)[0]

    def coordinate_gradient(self,x,which):
        return quad(lambda u:-2*self.price(u)[which]/self.variance(u)**1.5,0,x,epsabs=2.e-13,epsrel=2.e-13)[0]

    def count(self,x,d,dead,horizon,n):
        if not isinstance(n,int) or n<1 or d<=0 or dead<0 or horizon<0:
            raise ValueError('invalid firing index, reset, refractory duration or horizon')
        if x<=0 and n==1:
            return np.array([1.,0.,0.])
        x=max(x,0.)
        active=horizon-(n-1)*dead
        if active<=0:return np.zeros(3)
        z=self.coordinate(x)+(n-1)*self.coordinate(d)
        size=np.sqrt(active);m=self.drift
        v=(-z-m*active)/size;u=(m*active-z)/size
        reflected=np.exp(-2*m*z+log_ndtr(u))
        probability=ndtr(v)+reflected
        grad_z=-(norm.pdf(v)+np.exp(-2*m*z+norm.logpdf(u)))/size-2*m*reflected
        derivatives=[grad_z*(self.coordinate_gradient(x,k)+(n-1)*self.coordinate_gradient(d,k)) for k in (0,1)]
        return np.array([probability,*derivatives])

    def physical_drift(self,x):
        e,p=self.price(x)
        step=2.e-5
        ep=(self.price(x+step)[0]-self.price(x-step)[0])/(2*step)
        pp=-(1+x)**(-self.pricer.gamma-1)
        eq=self.equity_gain*ep;put=self.put_gain*pp;base=self.drift*np.sqrt(self.variance(x))
        return dict(base=base,equity=eq,put=put,total=base+eq+put,variance=self.variance(x),coordinate=self.coordinate(x))


def experiments(pricer):
    x,d,dead,t=.35,.20,.08,1.
    cell=RolloverCell(pricer)
    result=[]
    for n in range(1,6):
        v=cell.count(x,d,dead,t,n)
        steps=[1.e-6,1.e-6]
        fd=[]
        for key,eps in zip(('equity_gain','put_gain'),steps):
            old=getattr(cell,key);setattr(cell,key,old+eps)
            up=cell.count(x,d,dead,t,n)[0]
            setattr(cell,key,old-eps);down=cell.count(x,d,dead,t,n)[0]
            setattr(cell,key,old);fd.append((up-down)/(2*eps))
        assert np.max(abs(v[1:]-fd))<2.e-8
        result.append(dict(n=n,tail=v[0],d_equity_gain=v[1],d_put_gain=v[2],finite_difference=fd))
    reset_z=cell.coordinate(d)
    rate=1/(dead+reset_z/-cell.drift)
    inferred_drift=-reset_z/(1/rate-dead)
    locations=[.10,.22,.40,.72,1.2]
    design=np.array([[1.,4*cell.price(i)[0],4*cell.price(i)[1]] for i in locations])
    truth=np.array([cell.noise**2,cell.equity_gain,cell.put_gain])
    instantaneous=design@truth
    direct=np.linalg.lstsq(design,instantaneous,rcond=None)[0]
    assert np.max(abs(direct-truth))<1.e-12
    rng=np.random.default_rng(81306)
    fits={}
    for n in [200,2000,20000]:
        # Known instantaneous Gaussian increment law, before finite-window bias.
        observed=instantaneous[None,:]*rng.chisquare(n-1,size=(10000,len(locations)))/(n-1)
        estim=observed@np.linalg.pinv(design).T
        fits[str(n)]={'trials':len(estim),'any_negative_fraction':float(np.mean((estim<0).any(1))),
                      'median':np.median(estim,axis=0).tolist(),
                      'quantiles_2_5_97_5':np.quantile(estim,[.025,.975],axis=0).tolist()}
    return dict(financial=dict(boundary=pricer.boundary,gamma=pricer.gamma,denominated_equity_at_100=pricer.equity(np.log(100/pricer.boundary))),
                parameters=dict(a0=cell.noise,kappa_e=cell.equity_gain,kappa_p=cell.put_gain,mu=cell.drift,x=x,d=d,dead=dead,horizon=t),
                x_coordinate=cell.coordinate(x),reset_coordinate=reset_z,ordinary_long_run_rate=rate,inferred_mu=inferred_drift,
                count_tails=result,forces={str(u):cell.physical_drift(u) for u in [.02,.1,.35,.7,1.2]},
                local_variance_edit=dict(margins=locations,design=design.tolist(),condition=np.linalg.cond(design),exact=direct.tolist(),sampling=fits))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('pricing',type=Path);parser.add_argument('out',type=Path)
    args=parser.parse_args();results=experiments(load_pricer(args.pricing))
    args.out.write_text(json.dumps(results,indent=2,allow_nan=False)+'\n')
