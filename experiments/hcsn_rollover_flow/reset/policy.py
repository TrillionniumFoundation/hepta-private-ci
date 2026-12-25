"""Bounded C1 local reset through the existing quote-neuron input."""
import numpy as np

from implicit.cell import prescribe, R0

RAMP = 6
STEPS = 120


def cap(x, level, shoulder):
    """Identity to level-shoulder; quadratic shoulder ending at level+shoulder."""
    a = np.abs(x)
    gap = np.clip(level+shoulder-a,0.,2*shoulder)
    smooth = level-gap*gap/(4*shoulder)
    return np.where(a<=level-shoulder,x,np.copysign(smooth,x))


def target(i,s,h):
    if not 0<=i<STEPS:
        raise ValueError("Reset clock outside scheduled steps")
    if i<RAMP:
        return (1-1/(RAMP-i))*s
    if i==STEPS-1:
        return np.zeros_like(s)
    return cap(20*(h-R0-.01*s),.2,.02)


def command(i,s,h):
    """Use measured current s,h (scalar or arrays). Clock starts at zero."""
    u,_ = prescribe(s,h,target(i,s,h),.45,1.)
    return cap(u,.528,.008)
