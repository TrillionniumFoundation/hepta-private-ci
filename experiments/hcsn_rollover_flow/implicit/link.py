"""Scale-safe analytic quote relay and independent gradient/chain checks."""
import json

import numpy as np

from implicit.cell import R0, step, preactivation
from implicit.tube import LEVEL, NOISE, READ_ERROR, WRITE_ERROR, relay


def transfer(y, z, adjoint=None):
    """Pulse from two quotes. If supplied, pull the pulse adjoint back to both reads."""
    y,z = np.asarray(y,dtype=float),np.asarray(z,dtype=float)
    scale = float(LEVEL)**2
    v = (.5/scale)*(y*y+z*z)
    # Use a reciprocal in the upper range. Same rational function on both ranges.
    t = np.where(v>1,1/np.maximum(v,1),v)
    denom = 1+t**12
    pulse = -.5*np.where(v>1,1,t**12)/denom
    if adjoint is None:
        return pulse
    dv = -6*np.where(v>1,t**13,t**11)/denom**2
    c = dv*adjoint/scale
    return pulse,(c*y,c*z)


def check():
    rng = np.random.default_rng(5741)
    y,z = rng.uniform(-.026,.026,(2,512))
    y[0],z[0] = float(LEVEL),float(LEVEL)
    y[1] = z[1] = 0.
    u,(dy,dz) = transfer(y,z,1.)
    assert max(abs(a-relay(float(x),float(w))) for a,x,w in zip(u,y,z)) < 2.e-15
    a,b = rng.normal(size=(2,len(y)))
    h = 5.e-8
    diff = (transfer(y+h*a,z+h*b)-transfer(y-h*a,z-h*b))/(2*h)
    exact = a*dy+b*dz
    err = float(np.max(abs(diff-exact)/(1+abs(exact))))
    assert err < 2.e-7
    # Every stage has its own previously quiet receiver. All clocks are in local ticks.
    lanes,layers = 32,32
    high = np.arange(lanes)%2==1
    u = -.5*high
    smallest,largest = 1.,0.
    for _ in range(layers):
        s,h = step(np.zeros(lanes),np.full(lanes,R0),u,.45,1.)
        first = rng.integers(103,261,size=lanes)
        second = first+rng.integers(34,39,size=lanes)
        y,z = np.zeros(lanes),np.zeros(lanes)
        for t in range(2,1+max(second)):
            s,h = step(s,h,float(NOISE)*rng.choice([-1,1],size=lanes),.45,1.)
            y = np.where(t==first,np.expm1(s),y)
            z = np.where(t==second,np.expm1(s),z)
        # Adversarial read direction for this protocol: cancel highs, enlarge lows.
        def distort(x):
            e = float(READ_ERROR)
            return np.copysign(np.where(high,np.maximum(0,abs(x)-e),abs(x)+e),x)
        pulse = transfer(distort(y),distort(z))
        pre = preactivation(pulse,1.)
        u = .55*np.tanh(pre)+np.where(high,1.,-1.)*float(WRITE_ERROR)
        assert (abs(u[~high])<=float(NOISE)).all() and (abs(u[high]+.5)<=.02).all()
        smallest = min(smallest,float(np.min(abs(u[high]))))
        largest = max(largest,float(np.max(abs(u[~high]))))
    return dict(scaled_gradient_error=err,lanes=lanes,layers=layers,
                smallest_high_write=smallest,largest_low_write=largest)


if __name__=="__main__":
    print(json.dumps(check(),sort_keys=True))
