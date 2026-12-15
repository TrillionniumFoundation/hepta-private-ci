"""Dyadic root lottery. Sampling commits to one policy before any service events."""
from bisect import bisect_right
from dataclasses import dataclass
import numpy as np

from mixture import price


@dataclass(frozen=True)
class Lottery:
    cuts: tuple  # increasing upper endpoints. Residual draws use policy index 0.
    gain: float
    floor: float

    def dispatch(self, draw):
        if type(draw) is not int or not 0 <= draw < (1<<32):
            raise ValueError("expected one uniform unsigned 32-bit draw")
        j = bisect_right(self.cuts,draw)
        return j+1 if j<len(self.cuts) else 0


def compile_lottery(weights, changes, fitted, gain, epsilon, gamma):
    """Round toward the baseline. Re-evaluate both conditions before authorizing a mix."""
    x = np.asarray(weights,float)
    if (x.ndim != 1 or len(x)!=len(gain) or not np.isfinite(x).all()
            or x.min()<0. or x.sum()>1.+1.e-12 or not 0<=epsilon<=1
            or not np.isfinite(gamma) or gamma<0):
        raise ValueError("bad weights or risk profile")
    width = 1<<32
    size = np.floor(width*x).astype(np.int64)
    if int(size.sum())>width:
        raise ArithmeticError("dyadic overflow")
    y = size.astype(float)/width
    delta = y@changes
    floor = float(np.min(delta@fitted) - epsilon*np.abs(delta).sum())
    value = price(y,gain,gamma)
    if not np.isfinite((value,floor)).all():
        raise ArithmeticError("invalid evaluation")
    if min(value,floor)<=1.e-10:
        return Lottery((),0.,0.)
    return Lottery(tuple(int(i) for i in size.cumsum()),value,floor)


if __name__=="__main__":
    d = np.array([[1.,0.,-1.],[0.,1.,-1.]])
    c = np.array([[.8,.4],[.4,.8],[.5,.5]])
    z = np.array([.8,.2])
    route = compile_lottery([.65,.35],d,c,z,.01,2.)
    assert route.gain>0. and route.floor>0.
    for a in (0,route.cuts[0]-1):
        assert route.dispatch(a)==1
    for a in (route.cuts[0],route.cuts[1]-1):
        assert route.dispatch(a)==2
    if route.cuts[1]<1<<32:
        assert route.dispatch(route.cuts[1])==0
    invalid = compile_lottery([1.,0.],d,c,z,.01,2.)
    assert invalid.dispatch(0)==invalid.dispatch((1<<32)-1)==0
    for a in (-1,1<<32,True,0.5):
        try:
            route.dispatch(a)
        except ValueError:
            continue
        raise AssertionError("invalid event accepted")
    print("dyadic selection and fallback checks passed")
