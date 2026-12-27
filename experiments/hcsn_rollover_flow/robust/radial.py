"""Bounded-input HCSN variant. Coefficients use exact dual-contact channels.

The exact ODE is described in ROBUST.md. All numerical experiments are
consistency checks, not part of the proof.
"""
import numpy as np
from theory.contact import match,contact_channels

KERNEL=match()
B=.05
INNER=.032
OUTER=.120
NOISE=.0003
HALF_SCALE_2=np.sqrt(.0004*.0005)


def rates(x,mode="hx"):
    x=np.asarray(x)
    if mode=="constant":
        return np.full_like(x,2.,dtype=float),np.full_like(x,1.,dtype=float)
    A,R,_,_=contact_channels(KERNEL,x)
    a=A/(1+A)
    if mode=="no_call":
        a=0.
    elif mode=="no_risk":
        R=0.
    gain=2+.25*(R+a)
    omega=1+.2*(R-a)
    if mode=="no_rotation":
        omega=0.*omega
    elif mode=="no_radial":
        gain=0.*gain
    elif mode not in ("hx","no_call","no_risk"):
        raise ValueError(mode)
    return gain,omega


def field(y,w=0.,mode="hx"):
    """State shape (...,2). Caller provides bounded two-coordinate input w."""
    y=np.asarray(y)
    x=B+y[...,0]
    k,omega=rates(x,mode)
    q=np.sum(y*y,axis=-1)
    g=k*(q/INNER**2-1)*(1-q/OUTER**2)
    Jy=np.stack((-y[...,1],y[...,0]),axis=-1)
    return g[...,None]*y+np.asarray(omega)[...,None]*Jy+w


def encode(y):
    """Only the positive boundary is sent."""
    return KERNEL.B*np.exp(y[...,0])


def receive(B1,B2,err1=0.,err2=0.):
    l1=np.log(B1/KERNEL.B)+err1
    l2=np.log(B2/KERNEL.B)+err2
    ms=.5*(l1*l1+l2*l2)
    return .09*ms/(HALF_SCALE_2+ms)
