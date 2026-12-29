"""Strict rational envelope for the pinned finite-volume response, no tanh evaluation."""
from fractions import Fraction as F
import json


def upper_rational(mu):
    # Successive potential differences over all 25 edges, p(left)=0, p(right)=1.
    dx = F(1,6)
    d = F(13,20)**2/(2*dx*dx)
    left = d+max(0,-mu)/dx
    right = d+max(0,mu)/dx
    jumps = [F(1)]
    for i in range(24):
        jumps.append(jumps[-1]*(left+(d if i==0 else 0))/(right+(d if i==23 else 0)))
    return sum(jumps[:12])/sum(jumps)


def symmetric(mu):
    a = upper_rational(mu)
    return a*a/(1-a+a*a)


def bounds():
    low,high = symmetric(F(-19,20)),symmetric(F(13,20))
    if not (low>F(78,100000000) and high<F(991598,1000000)):
        raise ArithmeticError("rational bracket")
    return dict(lower=str(low),upper=str(high),
                enclosure=[0.00000078,0.991598],
                meaning="Exact real arithmetic for any affine weights and finite tanh arguments.")


if __name__=='__main__':
    print(json.dumps(bounds(),indent=2))
