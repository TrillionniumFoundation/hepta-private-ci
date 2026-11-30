"""Uniform error in a positive future-time window from quantized crossing channels."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.special import log_ndtr
from sklearn.metrics import balanced_accuracy_score


def hit(x,t,mu,sigma):
    w=sigma*np.sqrt(t)
    return np.exp(log_ndtr((-x-mu*t)/w))+np.exp(-2*mu*x/sigma**2+log_ndtr((-x+mu*t)/w))


def curvature_bound(mu,sigma,tmax):
    a=abs(mu)*np.sqrt(tmax)/sigma
    b=[1.]+[(k/np.e)**(k/2.) for k in (1,2,3)]
    return (b[3]+3*a*b[2]+(1+2*a*a)*b[1]+a*b[0])/(2*np.sqrt(2*np.pi))


def packet_error(mu,sigma,tmin,tmax,size,bits):
    spacing=np.log(tmax/tmin)/(size-1)
    quant=0. if bits is None else 0.5/(2**bits-1)
    return curvature_bound(mu,sigma,tmax)*spacing**2/8 + quant


def interpolate(values,log_t,tmin,tmax):
    position=(log_t-np.log(tmin))/np.log(tmax/tmin)*(values.shape[-1]-1)
    i=np.clip(np.floor(position).astype(int),0,values.shape[-1]-2)
    frac=np.clip(position-i,0,1)
    return values[...,i]*(1-frac)+values[...,i+1]*frac


def quantize(y,bits):
    if bits is None:return y
    levels=2**bits-1
    return np.rint(np.clip(y,0.,1.)*levels)/levels


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,default=Path("horizon_packet.json"))
    f=p.parse_args()
    tmin=.01;tmax=1.;sigma=.23
    mu=.08-.02-.5*sigma**2
    query=np.geomspace(tmin,tmax,1101)
    distance=np.geomspace(1e-4,1.7,321)
    dense=hit(distance[:,None],query[None,:],mu,sigma)
    rows=[]
    for n in (3,5,9,17,33):
        knots=np.geomspace(tmin,tmax,n)
        exact=hit(distance[:,None],knots,mu,sigma)
        for bits in (None,8,12):
            recon=interpolate(quantize(exact,bits),np.log(query),tmin,tmax)
            measured=float(abs(recon-dense).max())
            bound=packet_error(mu,sigma,tmin,tmax,n,bits)
            if measured>bound+2e-13:raise AssertionError("uniform analytic bound violated")
            rows.append(dict(channels=n,bits=bits,per_packet_bits=n*bits if bits else None,
                             sampled_max_error=measured,all_populations_uniform_bound=bound))
    # Controlled deadline classification, independent of emission history: each query chooses
    # which of two heterogeneous populations is more likely to fire before its supplied cutoff.
    # A physical/measured event would be noisy; these exact labels test transmission only.
    rng=np.random.default_rng(924816)
    ncase=10000; atoms=6
    margins=np.exp(rng.uniform(np.log(.008),np.log(.8),(2,ncase,atoms)))
    weights=rng.dirichlet(np.full(atoms,.75),size=(2,ncase))
    t=np.exp(rng.uniform(np.log(tmin),np.log(tmax),ncase))
    source=np.sum(weights*hit(margins,t[None,:,None],mu,sigma),axis=2)
    truth=source.argmax(axis=0)
    deadline=[]
    for n in (3,5,9,17,33):
        knots=np.geomspace(tmin,tmax,n)
        channels=np.einsum("bik,bikj->bij",weights,hit(margins[...,None],knots,mu,sigma))
        for bits in (8,12):
            pred=np.stack([np.sum(quantize(channels[i],bits)*interpolation_coefficients(t,knots),axis=1)
                           for i in range(2)])
            guess=pred.argmax(axis=0)
            err=packet_error(mu,sigma,tmin,tmax,n,bits)
            secure=abs(source[0]-source[1])>2*err
            # A different, runtime-observable decision test uses ONLY the received scores.
            received_secure=abs(pred[0]-pred[1])>2*err
            if np.any((truth!=guess)&(secure|received_secure)):
                raise AssertionError("classification margin guarantee violated")
            deadline.append(dict(channels=n,bits=bits,per_population_packet_bits=n*bits,
                                 correct=int(np.sum(truth==guess)),
                                 ties=int((abs(pred[0]-pred[1])<1e-14).sum()),
                                 balanced_accuracy=float(balanced_accuracy_score(truth,guess)),
                                 true_margin_guaranteed=int(secure.sum()),
                                 received_margin_guaranteed=int(received_secure.sum()),
                                 max_score_error=float(abs(pred-source).max())))
    result=dict(source_hash=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                tmin=tmin,tmax=tmax,mu=mu,sigma=sigma,curvature_bound=curvature_bound(mu,sigma,tmax),
                dense_checks=rows,deadline_classification=dict(cases=ncase,atoms_per_population=atoms,
                   class_counts=np.bincount(truth).tolist(),rows=deadline))
    f.out.write_text(json.dumps(result,indent=2)+"\n")


def interpolation_coefficients(t,knots):
    log_times=np.log(t)
    j=np.clip(np.searchsorted(np.log(knots),log_times,side="right")-1,0,len(knots)-2)
    lam=np.log(t/knots[j])/np.log(knots[j+1]/knots[j])
    coeff=np.zeros((len(t),len(knots)))
    coeff[np.arange(len(t)),j]=1-lam
    coeff[np.arange(len(t)),j+1]=lam
    return coeff


if __name__=="__main__":main()
