"""Observable terminal-clock identifiability for delayed launches in a two-branch race."""
import numpy as np
from scipy.special import log_ndtr
T=np.arange(9)*.5
LAGS=np.arange(-8,9)*.5
# Fast and slow conditional clocks. Each marginal has the same two equally probable modes in every coupling.
U=np.array([[.30,1.30],[.48,1.42]])
W=np.array([[-.5,.35],[-.25,.40]])
DELAYS=np.array([.18,.63])

def survivor(t,j,mode):
    age=np.asarray(t)-DELAYS[j]
    z=np.maximum(age,1e-10)
    a,v=U[j,mode],W[j,mode]
    hit=np.exp(np.minimum(0,np.logaddexp(log_ndtr((-a-v*z)/np.sqrt(z)),-2*a*v+log_ndtr((-a+v*z)/np.sqrt(z)))))
    return np.where(age>0,1-hit,1.)

def marginal(t,j):
    return .5*(survivor(t,j,0)+survivor(t,j,1))

def joint(x,y,coupling):
    if coupling=='independent':return marginal(x,0)*marginal(y,1)
    ix=0 if coupling=='shared' else 1
    return .5*(survivor(x,0,0)*survivor(y,1,ix)+survivor(x,0,1)*survivor(y,1,1-ix))

def race_survival(t,lag,coupling):
    return joint(np.maximum(t-max(lag,0),0),np.maximum(t+min(lag,0),0),coupling)

def single_lag(baseline,delayed):
    """Unconstrained plug-in. They share exact F=0 at t=0; grids are one launch lag apart."""
    if min(baseline)<=0 or min(delayed)<=0:raise ValueError('empty_at_risk_set')
    logs=np.cumsum(np.log(baseline)-np.log(delayed))
    first=np.exp(logs)
    return np.stack([first,baseline/first])

def recover_surface(curves):
    n=curves.shape[-1]
    i,j=np.indices((n,n))
    return curves[n-1+j-i,np.maximum(i,j)]

def sample_time(rng,stage,mode):
    values=np.empty(len(mode))
    for m in (0,1):
        use=mode==m;n=use.sum()
        a,v=U[stage,m],W[stage,m]
        t=rng.wald(a/abs(v),a*a,n)
        if v>0:t[rng.random(n)>np.exp(-2*a*v)]=np.inf
        values[use]=t+DELAYS[stage]
    return values

def draw(rng,n,lag,coupling,kind='race'):
    m=rng.integers(2,size=n)
    if coupling=='independent':m2=rng.integers(2,size=n)
    elif coupling=='shared':m2=m
    else:m2=1-m
    x=sample_time(rng,0,m)+max(lag,0)
    y=sample_time(rng,1,m2)+max(-lag,0)
    if kind=='race':return np.minimum(x,y),(x<y).astype(int)
    if kind=='route':
        route=rng.random(n)<.4
        return np.where(route,x,y),route.astype(int)
    if kind=='serial':return x+y,np.zeros(n,dtype=int)
    raise ValueError(kind)

def mark_marginals(times,marks):
    """Cause-specific cumulative hazards under independent censoring by the competing unit."""
    idx=np.argsort(times);event=times[idx]
    before=np.searchsorted(event,T,side='right')
    selected=marks[idx]
    risk=np.arange(len(times),0,-1)
    out=[]
    for mark in [1,0]:
        cum=np.r_[0.,np.cumsum((selected==mark)/risk)]
        out.append(np.exp(-cum[before]))
    return np.array(out)

def observed_curve(times):
    return (times[:,None]>T).mean(0)
