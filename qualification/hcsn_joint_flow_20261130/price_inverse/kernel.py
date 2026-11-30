"""Scoring primitives. Dimensionless clock s=t/T, a=mu/sigma^2, v=sigma^2*T."""
import math

import numpy as np
from scipy.special import ndtr

X=np.array([.07,.23,.43])
WIDTHS=(.10,.30,.60)
SIZES=(64,512,4096)
PROTOCOL="c0707b0d3bde48f237f710beccff6c6c124ef31dbd3d6f809388a99f9106f850"


def cdf(a,v,x,s):
    scale=np.sqrt(v*s)
    z1=-x/scale-a*scale
    z2=-x/scale+a*scale
    reflect=np.exp(-2*a*x)*ndtr(z2)
    F=ndtr(z1)+reflect
    d_a=-2*x*reflect
    d_lv=x*np.exp(-z1*z1/2)/(math.sqrt(2*math.pi)*scale)
    return F,np.stack((d_a,d_lv),axis=-1)


def density(a,v,x):
    return x*np.exp(-(x+a*v)**2/(2*v))/np.sqrt(2*math.pi*v)


def interpolate(x,central_density):
    if np.min(central_density)<=0:
        return dict(status="empty cell")
    y=np.log(central_density/x)
    coefficients=np.linalg.solve(np.vander(x,3,increasing=True),y)
    c,lin,quad=coefficients
    if quad>=0:
        return dict(status="nonpositive variance",quadratic=float(quad))
    a,v=-lin,-.5/quad
    mismatch=c+.5*(np.log(2*np.pi*v)+a*a*v)
    return dict(status="valid",a=float(a),v=float(v),log_intercept_mismatch=float(mismatch))


def rates(a,v,gamma):
    rt=v*(gamma*gamma/2-a*gamma)
    return rt,rt-a*v-v/2
