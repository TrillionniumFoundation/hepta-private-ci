"""Exact mathematical loss ranges for a rectangular first-passage parameter box.

Numerical evaluations are float64, not outward-rounded interval arithmetic.
The observation is an exact event time or an independent right censor, with
known positive noise. Hidden encoders and floating-point accumulation are not
covered by a coefficient representation bound alone.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.special import log_ndtr, logsumexp


def event_loss(u, mu, t, sigma):
    u,mu,t,sigma = np.broadcast_arrays(*map(lambda x: np.asarray(x,dtype=float),(u,mu,t,sigma)))
    if not all(np.all(np.isfinite(x)) for x in (u,mu,t,sigma)) or any(np.any(x <= 0) for x in (u,t,sigma)):
        raise ValueError('require finite parameters and positive margin, time and noise')
    with np.errstate(over='ignore',invalid='ignore',divide='ignore'):
        width=sigma*np.sqrt(t)
        standardized=(u+mu*t)/width
        answer=.5*np.log(2*np.pi)+np.log(sigma)+1.5*np.log(t)-np.log(u)+.5*standardized**2
    if np.any(~np.isfinite(answer)) or np.any(~np.isfinite(width)) or np.any(width <= 0):
        raise ArithmeticError('event log loss or its scaling is outside finite float64 range')
    return answer


def _high_precision_censor(u, mu, t, sigma):
    """Resolve cancellation before rounding the final log probability to float64."""
    import mpmath as mp

    with mp.workdps(50):
        x, drift, time, noise = map(mp.mpf, (u, mu, t, sigma))
        scale = noise*mp.sqrt(time)
        lost = max(0, int(mp.ceil(mp.log10((1+x+abs(drift)*time+scale)/x))))
        tail = max(0, int(mp.ceil(mp.log10(1+(drift*mp.sqrt(time)/noise)**2))))
    # Required digits are set before evaluating: two equal low-precision answers
    # alone would not detect a tiny margin already lost when forming u+mu*t.
    previous = None
    for digits in (80+lost+tail, 130+lost+tail, 230+lost+tail):
        with mp.workdps(digits):
            x, drift, time, noise = map(mp.mpf, (u, mu, t, sigma))
            width = noise*mp.sqrt(time)
            first = mp.log(mp.erfc(-(x+drift*time)/(width*mp.sqrt(2)))/2)
            second = -2*x*drift/noise**2 + mp.log(mp.erfc(-(-x+drift*time)/(width*mp.sqrt(2)))/2)
            if second >= first:
                continue
            answer = float(-first-mp.log(-mp.expm1(second-first)))
        if not np.isfinite(answer):
            raise ArithmeticError('survival log loss is outside finite float64 range')
        if previous is not None and abs(answer-previous) <= 2*np.finfo(float).eps*max(1,abs(answer)):
            return answer
        previous = answer
    raise ArithmeticError('high-precision survival subtraction did not stabilize')


def censor_loss(u, mu, t, sigma):
    u,mu,t,sigma = np.broadcast_arrays(*map(lambda x: np.asarray(x,dtype=float),(u,mu,t,sigma)))
    if not all(np.all(np.isfinite(x)) for x in (u,mu,t,sigma)) or any(np.any(x <= 0) for x in (u,t,sigma)):
        raise ValueError('require finite parameters and positive margin, time and noise')
    with np.errstate(over='ignore',invalid='ignore',divide='ignore'):
        width = sigma*np.sqrt(t)
        first = log_ndtr((u+mu*t)/width)
        reflected = -2*u*mu/(sigma*sigma)
        second = reflected+log_ndtr((-u+mu*t)/width)
        difference = second-first
        scale = 1+abs(first)+abs(second)+abs(reflected)
        refine = (~np.isfinite(scale)) | (-difference <= 1e-7*scale)
    result = np.empty(u.shape)
    regular = ~refine
    result[regular] = -first[regular]-np.log(-np.expm1(difference[regular]))
    for index in np.flatnonzero(refine.ravel()):
        result.ravel()[index] = _high_precision_censor(*(float(x.ravel()[index]) for x in (u,mu,t,sigma)))
    return result


def exact_box(u_bounds, mu_bounds, time, sigma, event):
    """Mathematical extrema: monotone survival, convex event loss with no interior critical point."""
    ulo, uhi = u_bounds
    mlo, mhi = mu_bounds
    if not (np.all(np.isfinite((ulo,uhi,mlo,mhi,time,sigma)))
            and 0 < ulo <= uhi and mlo <= mhi and time > 0 and sigma > 0):
        raise ValueError('invalid physical parameter box')
    if not event:
        return float(censor_loss(uhi,mhi,time,sigma)), float(censor_loss(ulo,mlo,time,sigma))
    corners = [(u, mu) for u in (ulo,uhi) for mu in (mlo,mhi)]
    candidates = [(u,float(np.clip(-u/time,mlo,mhi))) for u in (ulo,uhi)]
    for mu in (mlo,mhi):
        b = mu*time
        width = sigma*np.sqrt(time)
        if not np.isfinite(b) or not np.isfinite(width) or width <= 0:
            raise ArithmeticError('event minimizer scaling is outside finite float64 range')
        scale=max(abs(b),width)
        root = np.hypot(b/scale,2*(width/scale))
        # Avoid loss of significant digits when b is large and positive.
        optimum = width*(2*(width/scale)/(root+b/scale)) if b >= 0 else .5*scale*(root-b/scale)
        candidates.append((float(np.clip(optimum,ulo,uhi)),mu))
    lower = min(event_loss(u,mu,time,sigma) for u,mu in candidates)
    upper = max(event_loss(u,mu,time,sigma) for u,mu in corners)
    return float(lower),float(upper)


def analytic_gradient(point, t, sigma):
    u,mu = point
    return np.array([-1/u+(u+mu*t)/(sigma*sigma*t),(u+mu*t)/(sigma*sigma)])


def verification():
    rng = np.random.default_rng(202612014)
    max_minimum_difference = 0.
    maximum_enclosure_violation = 0.
    for _ in range(256):
        ulo = rng.uniform(.05,1.5)
        uhi = ulo+rng.uniform(.001,1.8)
        mlo = rng.uniform(-2.,1.)
        mhi = mlo+rng.uniform(.001,2.)
        t,sigma = rng.uniform(.05,3.),rng.uniform(.5,1.5)
        lo,hi = exact_box((ulo,uhi),(mlo,mhi),t,sigma,True)
        solved = minimize(lambda p:(event_loss(p[0],p[1],t,sigma),analytic_gradient(p,t,sigma)),
                          [(ulo+uhi)/2,(mlo+mhi)/2],jac=True,method='L-BFGS-B',
                          bounds=((ulo,uhi),(mlo,mhi)),options=dict(ftol=1e-14,gtol=1e-10,maxiter=1000))
        max_minimum_difference = max(max_minimum_difference,abs(float(solved.fun)-lo))
        u = rng.uniform(ulo,uhi,129)
        mu = rng.uniform(mlo,mhi,129)
        for event in (False,True):
            lo,hi = exact_box((ulo,uhi),(mlo,mhi),t,sigma,event)
            actual = (event_loss if event else censor_loss)(u,mu,t,sigma)
            maximum_enclosure_violation = max(maximum_enclosure_violation,float((lo-actual).max()),
                                               float((actual-hi).max()))
    assert max_minimum_difference < 1e-8 and maximum_enclosure_violation < 1e-10
    # These cases previously silently lost precision while second-first stayed
    # negative; positivity of that subtraction is not a sufficient condition.
    import mpmath as mp
    edge_cases=[]
    for u,mu in ((1.,-10.),(.01,-50.),(1e-12,-2.),(1e-20,1.),(1e-40,1.)):
        actual=float(censor_loss(u,mu,1.,1.))
        with mp.workdps(200):
            x,drift=mp.mpf(u),mp.mpf(mu)
            cdf=lambda z: mp.erfc(-z/mp.sqrt(2))/2
            reference=float(-mp.log(cdf(x+drift)-mp.exp(-2*x*drift)*cdf(-x+drift)))
        error=abs(actual-reference)
        assert error < 5e-10
        edge_cases.append(dict(margin=u,drift=mu,loss=actual,reference=reference,absolute_error=error))
    event_edges=[]
    for time,noise in ((1e-300,1.),(1.,1e-200)):
        optimum=noise*np.sqrt(time)
        lower,upper=exact_box((.5*optimum,2*optimum),(0.,0.),time,noise,True)
        reference=.5*np.log(2*np.pi)+np.log(time)+.5
        assert abs(lower-reference)<5e-13
        event_edges.append(dict(time=time,noise=noise,minimum=lower,reference=reference,maximum=upper))
    return dict(boxes=256,interior_samples_per_box=129,independent_minimum_error=max_minimum_difference,
                maximum_enclosure_violation=maximum_enclosure_violation,cancellation_regressions=edge_cases,
                event_scaling_regressions=event_edges)


def representation_experiment():
    rng=np.random.default_rng(202612015)
    z=rng.normal(size=(4096,6))
    logits=np.column_stack((np.zeros(len(z)),z,-z))
    x=np.exp(logits-logsumexp(logits,axis=1)[:,None])
    a=rng.uniform(.45,1.55,x.shape[1])
    b=rng.uniform(-1.2,.8,x.shape[1])
    u,mu=x@a,x@b
    t=rng.uniform(.05,2.,len(x))
    event=rng.random(len(x))<.5
    records=[]
    for bits in (4,8):
        qmax=2**(bits-1)-1
        sa,sb=2*abs(a).max()/qmax,2*abs(b).max()/qmax
        aq,bq=np.rint(a/sa)*sa,np.rint(b/sb)*sb
        uq,mq=x@aq,x@bq
        eu=.5*sa*np.abs(x).sum(1)
        em=.5*sb*np.abs(x).sum(1)
        assert np.all(u-eu>0)
        nominal=np.where(event,event_loss(u,mu,t,1.),censor_loss(u,mu,t,1.))
        rounded=np.where(event,event_loss(uq,mq,t,1.),censor_loss(uq,mq,t,1.))
        ranges=np.array([exact_box((u[i]-eu[i],u[i]+eu[i]),(mu[i]-em[i],mu[i]+em[i]),
                                   t[i],1.,bool(event[i])) for i in range(len(x))])
        violation=max(float((ranges[:,0]-rounded).max()),float((rounded-ranges[:,1]).max()),0.)
        assert violation<1e-10
        safe_width=np.maximum(nominal-ranges[:,0],ranges[:,1]-nominal)
        records.append(dict(bits=bits,records=len(x),event_rows=int(event.sum()),
            fixed_feature_design_sha256=hashlib.sha256(x.tobytes()).hexdigest(),
            distance_step=float(sa),drift_step=float(sb),maximum_actual_nll_change=float(abs(rounded-nominal).max()),
            mean_actual_nll_change=float(abs(rounded-nominal).mean()),
            mean_worst_case_absolute_nll_bound=float(safe_width.mean()),
            maximum_enclosure_violation=violation))
    return records


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,default=Path(__file__).with_name('quantization_bounds_results.json'))
    args=parser.parse_args()
    result=dict(scope='known-noise first-passage loss; fixed exact features and coefficient rounding only',
                evaluations='float64 with adaptive mpmath survival-cancellation fallback; no outward-rounded arithmetic or hardware speed measurement',
                source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                independent_checks=verification(),representation=representation_experiment())
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps(result,indent=2))
