"""Two pasted channels from one HX contract, without an independent-hit hypothesis."""
from dataclasses import replace
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from hx_reference import HX

def contract(**kw):
    # Fractional coupon y=C/(R P). Both endpoint barriers solve Eq. (12).
    kw=dict(kw)
    a=HX(C=0.,**kw)
    b=replace(a,C=a.P*a.R)
    q=a._terms(0.,0.)[1]/a._terms(0.,a.R)[1]
    u=a.alpha*a.B/a.P-q*np.exp(-a.R*a.m)
    v=a.alpha*b.B/a.P-1
    if not (0<q<1 and u>0 and v<0):
        raise ValueError((float(u),float(v),float(q)))
    y=u/(u-v)
    h=replace(a,C=a.P*a.R*y)
    assert h.D>0 and abs(h.Q-q*h.D)<1e-12*abs(h.D)
    return h,float(q)

def pair(h,q,x,*,panic=False):
    x=np.asarray(x,float)
    u=np.maximum(x,0.)
    e,ex=h._equity(u)
    f,fx,_=h._terms(u,0.)
    g,gx,_=h._terms(u,h.R)
    if panic:
        p,px=f*(2-f),2*(1-f)*fx
    else:
        p,px=(f-q*g)/(1-q),(fx-q*gx)/(1-q)
    return e/(h.B+e),np.where(x<=0,1.,p),h.B*ex/(h.B+e)**2,np.where(x<=0,0.,px)

PANELS={"A":dict(alpha=.8),"B":dict(m=5.)}
