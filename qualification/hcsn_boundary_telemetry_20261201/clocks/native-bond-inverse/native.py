"""Two coupon-debt prices at a fixed endogenous He–Xiong boundary."""
from math import exp, log, sqrt
import numpy as np
from scipy.optimize import brentq
from scipy.special import log_ndtr

# Aggregate loan maturity is 1.0; shorter t means remaining maturity of an issued unit.
P=61.68
C=6.39
Q=.09
B=67.44151539060368
R=.6*B
A=C/Q
def price_parts(t,u,w):
    v=sqrt(w*w+2*Q)
    width=sqrt(t)
    F=exp(log_ndtr((-u-w*t)/width))+exp(-2*u*w+log_ndtr((-u+w*t)/width))
    G=exp((v-w)*u+log_ndtr((-u-v*t)/width))+exp((-v-w)*u+log_ndtr((-u+v*t)/width))
    safe=A+(P-A)*exp(-Q*t)
    loss=exp(-Q*t)*(P-A)*F+(A-R)*G
    return F,G,safe,loss

def loss(t,u,w):
    return price_parts(t,u,w)[-1]

def gradient(t,u,w):
    """Differentiate the two reflection formulas, including the discount's drift tilt."""
    v=sqrt(w*w+2*Q)
    width=sqrt(t)
    def Fd(drift):
        z=(-u-drift*t)/width
        ref=exp(-2*u*drift+log_ndtr((-u+drift*t)/width))
        f=exp(log_ndtr(z))+ref
        du=-2*exp(-z*z/2)/(sqrt(2*np.pi)*width)-2*drift*ref
        return f,du,-2*u*ref
    _,fu,fw=Fd(w)
    f,hu,hw=Fd(v)
    tilt=exp(u*(v-w))
    gu=tilt*(hu+(v-w)*f)
    gw=tilt*(hw*w/v+u*(w/v-1)*f)
    return exp(-Q*t)*(P-A)*np.array([fu,fw])+(A-R)*np.array([gu,gw])

def inverse(t1,target1,t2,target2,wrange=(0.,.23)):
    """Invert on a specified nonnegative drift interval; reject out-of-range target pairs."""
    if not (0<t1<t2<=1 and 0<=wrange[0]<wrange[1] and 0<target1<price_parts(t1,0.,0.)[-1]):
        raise ValueError("Invalid maturities, drift range or first credit loss")
    def implied_margin(w):
        hi=1.
        while loss(t1,hi,w)>target1:
            hi*=2
        return brentq(lambda u:loss(t1,u,w)-target1,0.,hi,xtol=3e-14)
    def second(w):
        return loss(t2,implied_margin(w),w)-target2
    a,b=wrange
    fa,fb=second(a),second(b)
    if fa*fb>0:
        raise ValueError("Pair implies a drift outside permitted domain")
    w=brentq(second,a,b,xtol=5e-14)
    return np.array([implied_margin(w),w])
