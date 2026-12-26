"""CPU benchmark using fixed-coordinate complex derivatives and independent samplers."""
import json
import math
from pathlib import Path

import numpy as np
from numpy.polynomial.legendre import leggauss

BASE=Path(__file__).resolve().parent
STEPS=65536
SEED=861932
H=1e-21


def compact(par,n,u):
    x,b,m,s,t,r,lam=par
    g=b-r
    h=b-x+n*g
    a=g*u
    z=h-a
    v=s*s*t
    k=(n>0)&(u>1)
    gap=np.where(k,2*g*(h+a-g)/v,2*h*a/v)
    base=np.where(k,2*(h-g)*(a-g)/v,0.)
    ll=np.log(g)-.5*(np.log(2*np.pi*v)+(z-m*t)**2/v)-base+np.log(-np.expm1(-gap))
    pay=.7*(b-a)+.33*n+.12*(n>=2)
    return ll,pay


def deterministic(row,limit):
    x,b,m,s,t,r,lam=p=np.array(row['parameters'])
    g=b-r
    # Both sides of the kink are integrated separately. Quadrature nodes
    # and the upper endpoint are fixed at their nominal coordinates.
    nodes,w=leggauss(128)
    end=max(2.,(b-x+abs(m*t)+13*s*np.sqrt(t))/g+1)
    u=np.r_[(nodes+1)/2,1+(end-1)*(nodes+1)/2]
    weights=np.r_[w/2,w*(end-1)/2]
    n=np.arange(limit+1)[:,None]
    def objective(z):
        l,f=compact(z,n,u)
        mass=np.exp(l)*weights
        return np.array([mass.sum(),(mass*f).sum()])
    values=objective(p)
    deriv=np.array([objective(p+1j*v).imag/H for v in np.eye(7)*H])
    err=max(abs(deriv[:,1]-row['gradient'][0]))
    assert err<1e-8 and np.max(abs(deriv[:,0]))<1e-10
    assert abs(values[0]-1)<1e-10 and abs(values[1]-row['expected'][-2])<1e-10
    return dict(mass=float(values[0]),pay=float(values[1]),gradient=deriv[:,1].tolist(),
                score_mean_error=float(max(abs(deriv[:,0]))),gradient_error=float(err))


def path(p,rng,n):
    # Draw actual first-passage times using the defective inverse Gaussian
    # directly. Only sample the endpoint on the final surviving interval.
    x,b,m,s,t,r,lam=p
    i=np.arange(n)
    left=np.ones(n)
    times=[]
    D=b-x
    w=np.zeros(n)
    counts=np.zeros(n,dtype=np.int64)
    first=np.full(n,np.inf)
    while len(i):
        h=.5*(s*rng.standard_normal(len(i)))**2/D
        c=abs(m)
        den=c+h+np.sqrt(h*(2*c+h))
        small=rng.random(len(i))*(den+c)<=den
        dt=D/den
        if c>0:
            dt[~small]=D*den[~small]/(c*c)
        if m<0:
            dt[rng.random(len(i))>=math.exp(2*m*D/(s*s))]=np.inf
        hit=dt<left[i]*t
        # Terminal draw via independent conditional rejection. The next
        # Gaussian and bridge uniform are repeated until survival.
        rest=i[~hit]
        while len(rest):
            scale=s*np.sqrt(left[rest]*t)
            z=m*left[rest]*t+scale*rng.standard_normal(len(rest))
            ok=np.log(rng.random(len(rest)))>=-2*D*np.maximum(D-z,0)/scale**2
            w[rest[ok]]=D/scale[ok]*np.log1p(-z[ok]/D)
            rest=rest[~ok]
        i=i[hit]
        if not len(i):
            break
        delta=dt[hit]/t
        if not times:
            first[i]=delta
        left[i]-=delta
        counts[i]+=1
        times.append((i,delta,left[i].copy()))
        D=b-r
    return counts,w,times,left,first


def chronological(par,draw):
    x,b,m,s,t,r,lam=par
    n,w,times,left,_=draw
    origin=np.where(n==0,x,r)
    d=b-origin
    width=s*np.sqrt(left*t)
    k=width*w/d
    v=origin-d*np.expm1(k)
    xi=(v-origin-m*left*t)/width
    ll=k-.5*(np.log(2*np.pi)+xi**2)+np.log(-np.expm1(-2*(d/width)**2*np.exp(k)))
    A=np.zeros_like(ll)
    for j,(idx,delta,remaining) in enumerate(times):
        D=b-(r if j else x)
        duration=t*delta
        scale=s*np.sqrt(duration)
        ll[idx]+=np.log(D/scale/delta)-.5*(np.log(2*np.pi)+((D-m*duration)/scale)**2)
        A[idx]+=np.exp(-lam*remaining*t)
    pay=.7*v+.33*n+.12*(n>=2)+.17*A
    return ll,pay,v,A


def stats(values,ref):
    avg=values.mean(0)
    se=values.std(0,ddof=1)/np.sqrt(len(values))
    deviation=abs(avg-ref)/np.maximum(se,1e-15)
    assert np.isfinite(deviation).all() and deviation.max()<6
    return dict(mean=avg.tolist(),se=se.tolist(),max_z=float(deviation.max()))


def monte(row,seed):
    p=np.array(row['parameters'])
    rng=np.random.default_rng(seed)
    draw=path(p,rng,STEPS)
    n,_,_,_,first=draw
    ll,pay,v,A=chronological(p,draw)
    values=np.column_stack((n,v,n>=2,first<=.5,A,pay))
    expected=row['expected']
    moment_stats=stats(values,expected[:5]+expected[-1:])
    # Reference mean is treated as a fixed variance-reduction baseline.
    score=[]
    grad=[]
    for h in np.eye(7)*H:
        l,f,*_=chronological(p+1j*h,draw)
        score.append(l.imag/H)
        grad.append(f.imag/H+(pay-expected[-1])*score[-1])
    return dict(moments=moment_stats,max_events=int(n.max()),
                gradients=stats(np.stack(grad,1),row['gradient'][1]),
                mean_score=stats(np.stack(score,1),np.zeros(7)))


def run():
    ref=json.loads((BASE/'reference.json').read_bytes())
    d=dict(draws=STEPS,seed=SEED,quadrature=[],independent_time=[])
    for j,row in enumerate(ref['rows']):
        d['quadrature'].append(deterministic(row,ref['limit']))
        d['independent_time'].append(monte(row,SEED+j))
    print(json.dumps(d,allow_nan=False,indent=2))


if __name__=='__main__':
    run()
