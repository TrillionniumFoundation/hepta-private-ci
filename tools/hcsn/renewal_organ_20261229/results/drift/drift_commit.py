"""Optional stricter guard, using only edit-bank observations. No test target in this interface."""
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import drift_guard as g
from drift_world import Q,R,S


def increment(z,d):
    # Outward interval for the output change. Both endpoints in the slab.
    g.check(np.all(np.abs(z)<=2*S//3) and np.all(np.abs(z+d)<=2*S//3),'endpoint')
    K=g.K
    h=(np.maximum(np.abs(z),np.abs(z+d))*K+S-1)//S
    m=K//4-(h*h+16*K-1)//(16*K)
    return np.minimum(m*d,(K//4)*d)//S,-((-np.maximum(m*d,(K//4)*d))//S)


def alignment(E,Te,W,D):
    # Reference is the same learned logit motion assigned to a different input.
    Z=g.exact_product(E,W)
    d=g.exact_product(E,D)
    z=Z+np.roll(d,1,axis=0)
    K=g.K
    lo,hi=increment(z,Z+d-z)
    h=(np.abs(z)*K+S-1)//S
    err=(h**3+48*K*K-1)//(48*K*K)
    a=K//2-np.rint(Te*K).astype(np.int64)
    lower=a+z*K//(4*S)-err
    upper=a-((-z)*K//(4*S))+err
    risk=2*np.maximum.reduce([lower*lo,lower*hi,upper*lo,upper*hi])+np.maximum(lo*lo,hi*hi)
    pairing=-sum(map(int,risk.sum(1)))
    denom=len(E)*g.M*K*K
    g.check(pairing>0,'no certified pairing gain')
    # If q = a*p+b, then q-p is monotone in p for either sign of a-1.
    # Require a rigorously separated rise and fall on every edit-bank row.
    i=np.argsort(Z,axis=1,kind='stable')
    l,h=increment(Z,d)
    low=np.take_along_axis(l,i,axis=1)
    high=np.take_along_axis(h,i,axis=1)
    rises=np.any(low[:,1:]>high[:,:-1],axis=1)
    falls=np.any(high[:,1:]<low[:,:-1],axis=1)
    g.check(bool(np.all(rises&falls)),'affine transformation not excluded')
    return dict(pairing_numerator=pairing,denominator=denom,
                pairing_gain_lower=pairing/denom,non_affine_rows=int((rises&falls).sum()))


def commit(P,Tp,E,Te,W,D):
    # All checks before publication. A failed condition returns the unchanged parent.
    try:
        risk=g.validate(P,Tp,E,Te,W,D)
        evidence=alignment(E,Te,W,D)
    except g.Rejected as ex:return W.copy(),dict(status='reject',reason=str(ex))
    return W+D,dict(status='commit',**evidence,risk=risk)
