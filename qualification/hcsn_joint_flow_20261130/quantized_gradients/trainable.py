"""Local derivatives of a stochastic finite-bit boundary signal in real speech."""
import argparse
from hashlib import sha256
import importlib.util
import itertools
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np
from numpy.polynomial import Polynomial
from scipy.special import log_ndtr, logsumexp, softmax
from threadpoolctl import threadpool_limits


def grad_x(distance,t,mu,sigma):
    z=distance/(sigma*np.sqrt(t)); a=mu*np.sqrt(t)/sigma
    return (-2*z*np.exp(-.5*(z+a)**2)/np.sqrt(2*np.pi)
            -2*a*z*np.exp(-2*a*z+log_ndtr(-z+a)))


def gradient_bound(mu,sigma,tmax):
    a=abs(mu)*np.sqrt(tmax)/sigma
    u=Polynomial([0,1]); z=u+a
    poly=.5*z*((1+z*u)*(u*u+2*a*u+1)+2*z*z)
    moment=np.array([1.]+[(k/np.e)**(k/2) for k in range(1,len(poly.coef))])
    return float(poly.coef@moment/np.sqrt(2*np.pi))


def local_loss(q,other,weights,target):
    scores=other+q@weights
    return logsumexp(scores,axis=-1)-scores[...,target]


def stats(y, derivative, other, w, target, bits, rng):
    levels=2**bits-1; step=1/levels
    pos=y*levels; lo=np.floor(pos).clip(0,levels-1)/levels
    p=(y-lo)*levels
    mask=np.array(list(itertools.product((False,True),repeat=len(y))))
    prob=np.prod(np.where(mask,p,1-p),axis=1)
    values=lo+mask*step
    losses=local_loss(values,other,w,target)
    scores=other+values@w
    pred=softmax(scores,axis=1)
    pred[:,target]-=1
    ste=float((prob@pred)@w.T@derivative)
    truth=0.; coord=np.zeros(len(y))
    for j in range(len(y)):
        # Other bits have their product distribution. Each paired difference
        # is conditioned on exactly the same other sampled coordinates.
        use=~mask[:,j]
        value=values[use]; jump=np.zeros(len(y));jump[j]=step
        others_prob=np.prod(np.where(np.delete(mask[use],j,axis=1),np.delete(p,j),1-np.delete(p,j)),axis=1)
        coord[j]=others_prob@(local_loss(value+jump,other,w,target)-local_loss(value,other,w,target))/step
        truth+=derivative[j]*coord[j]
    # Importance-sample one coordinate. Two model evaluations per derivative estimate.
    weights=np.abs(derivative)*np.linalg.norm(w-w.mean(axis=1,keepdims=True),axis=1)
    if not weights.sum()>0:raise ValueError("zero sampling mass")
    pj=weights/weights.sum()
    ns=512
    j=rng.choice(len(y),size=ns,p=pj)
    q=lo+(rng.uniform(size=(ns,len(y)))<p)*step
    low=q.copy();high=q.copy()
    low[np.arange(ns),j]=lo[j];high[np.arange(ns),j]=lo[j]+step
    samples=derivative[j]*(local_loss(high,other,w,target)-local_loss(low,other,w,target))/(step*pj[j])
    # For an affine-softmax head, one sampled forward pass supplies the full
    # vector of paired conditional secants via class-normalizer updates.
    cache_logits=other+q@w
    cache_logprob=cache_logits-logsumexp(cache_logits,axis=1,keepdims=True)
    width_high=(lo+step-q)[:,:,None]
    width_low=(lo-q)[:,:,None]
    upper=logsumexp(cache_logprob[:,None,:]+width_high*w[None,:,:],axis=2)
    lower=logsumexp(cache_logprob[:,None,:]+width_low*w[None,:,:],axis=2)
    cached=((upper-lower)/step-w[:,target])@derivative
    # Exact expected loss of stochastic rounding under linear perturbation of the probabilities.
    # The test uses a within-bin perturbation to preserve the same support.
    moving=abs(derivative)>1e-14
    dh=min(1e-5,.25*np.min(np.minimum(y[moving]-lo[moving],lo[moving]+step-y[moving])/abs(derivative[moving])))
    if dh <= 1e-11: raise ValueError("selected point too near knot for centered check")
    def expectation(offset):
        displaced=p+offset*derivative*levels
        return np.prod(np.where(mask,displaced,1-displaced),axis=1)@losses
    fd=(expectation(dh)-expectation(-dh))/(2*dh)
    # Verify that hard nearest rounding is locally constant around its own midpoint knots.
    dist_to_mid=np.abs(y-(lo+step/2))
    hhard=min(1e-5,.25*np.min(dist_to_mid[moving]/abs(derivative[moving])))
    unchanged=np.array_equal(np.rint((y+hhard*derivative)*levels),np.rint((y-hhard*derivative)*levels))
    gap=float(prob@losses-local_loss(y,other,w,target))
    centered=w-w.mean(axis=1,keepdims=True)
    jensen_upper=step**2*np.sum(centered**2)/16
    return dict(exact=float(truth),fd=float(fd),fd_abs_error=float(abs(truth-fd)),mean_ste=ste,
                mean_ste_abs_bias=float(abs(ste-truth)),mc512=float(samples.mean()),
                mc512_abs_error=float(abs(samples.mean()-truth)),
                cached_softmax_mc1_abs_error=float(abs(cached[0]-truth)),
                cached_softmax_mc8_abs_error=float(abs(cached[:8].mean()-truth)),
                cached_softmax_mc32_abs_error=float(abs(cached[:32].mean()-truth)),
                cached_softmax_mc512_abs_error=float(abs(cached.mean()-truth)),
                cached_softmax_se512=float(cached.std(ddof=1)/np.sqrt(ns)),mc512_se=float(samples.std(ddof=1)/np.sqrt(ns)),
                hard_frozen=bool(unchanged),jensen_gap=gap,jensen_upper=float(jensen_upper))


def main():
    ap=argparse.ArgumentParser();ap.add_argument("speech_code",type=Path);ap.add_argument("archive",type=Path)
    ap.add_argument("--out",type=Path,default=Path("gradient.json"));args=ap.parse_args()
    if sha256((args.speech_code/"speech.py").read_bytes()).hexdigest()!="8de98a1c4faacc9bddf4f9894437e1b56c227890375cbcb762594acbb703e111":
        raise ValueError("speech source mismatch")
    sys.path.insert(0,str(args.speech_code.resolve()))
    import speech
    import horizon_packet as packet
    if sha256(args.archive.read_bytes()).hexdigest()!="3c8c83404289c49631605421830872be337d92d887e61798385aacbe9423010d":
        raise ValueError("archive mismatch")
    with ZipFile(args.archive) as src:
        tr,labels=speech.load_utterances(src,"Train_Arabic_Digit.txt",6600)
        te,zt=speech.load_utterances(src,"Test_Arabic_Digit.txt",2200)
    mean=tr.mean(axis=(0,1)); std=tr.std(axis=(0,1))
    tr=(tr-mean)/std;te=(te-mean)/std
    sigma=.23;mu=.08-.02-.5*sigma**2;tmin=.01;tmax=1.
    qtime=np.exp(np.log(tmin)+(np.arange(19)+.5)*np.log(tmax/tmin)/19)
    knots=np.geomspace(tmin,tmax,5)
    c=gradient_bound(mu,sigma,tmax); dense=[]
    x=np.geomspace(1e-4,1.7,321)[:,None];tt=np.geomspace(tmin,tmax,1101)
    exact_grad=grad_x(x,tt,mu,sigma)
    for n in (3,5,9,17,33):
        t=np.geomspace(tmin,tmax,n)
        trial=grad_x(x,t,mu,sigma)@packet.interpolation_coefficients(tt,t).T
        dense.append(dict(n=n,measured=float(abs(trial-exact_grad).max()),
                          uniform_bound=c*(np.log(tmax/tmin)/(n-1))**2/8))
    with threadpool_limits(limits=1):
        features=speech.feature_matrix(tr,qtime,mu,sigma)
        w,b=speech.ridge(features,labels)
        knot_w=np.einsum("jk,gjc->gkc",packet.interpolation_coefficients(qtime,knots),w.reshape(52,19,10))
        rng=np.random.default_rng(552165)
        rows=[]
        for digit in range(10):
            for rep in (0,7,13,20):
                i=220*digit+rep;group=int(rng.integers(52))
                data=te[i].reshape(4,4,13)
                margins=.01+.55*speech.expit(data)
                y=packet.hit(margins[...,None],knots,mu,sigma).mean(axis=1).reshape(52,5)
                derivative=grad_x(margins[...,None],knots,mu,sigma).mean(axis=1).reshape(52,5)[group]
                for bits in (2,4,8):
                    fixed=packet.quantize(y,bits);fixed[group]=0.
                    other=b+np.einsum("gk,gkc->c",fixed,knot_w)
                    r=stats(y[group],derivative,other,knot_w[group],int(zt[i]),bits,rng)
                    rows.append(dict(index=i,group=group,bits=bits,**r))
    summary=[]
    for bits in (2,4,8):
        sel=[r for r in rows if r["bits"]==bits]
        if any(r['jensen_gap'] < -1e-12 or r['jensen_gap'] > r['jensen_upper']+1e-12 for r in sel):
            raise AssertionError("Jensen bound")
        summary.append(dict(bits=bits,n=len(sel),max_fd_abs_error=max(r['fd_abs_error'] for r in sel),
          median_exact_abs=float(np.median([abs(r['exact']) for r in sel])),
          median_ste_abs_bias=float(np.median([r['mean_ste_abs_bias'] for r in sel])),
          max_ste_abs_bias=max(r['mean_ste_abs_bias'] for r in sel),
          median_mc512_abs_error=float(np.median([r['mc512_abs_error'] for r in sel])),
          med_cached_abs_error={str(n):float(np.median([r[f'cached_softmax_mc{n}_abs_error'] for r in sel]))
                               for n in (1,8,32,512)},
          median_jensen_gap=float(np.median([r['jensen_gap'] for r in sel])),
          hard_locally_constant=sum(r['hard_frozen'] for r in sel)))
    out=dict(source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),gradient_curvature=c,dense=dense,summary=summary,rows=rows)
    args.out.write_text(json.dumps(out,indent=2)+"\n")


if __name__=="__main__":main()
