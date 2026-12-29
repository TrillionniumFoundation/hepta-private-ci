"""Prefix loss guard for already bounded binary64 predictions."""
from fractions import Fraction
from math import isqrt,nextafter

S=1<<61
LIMITS=(1/16,15/16)


def scaled(value):
    value=float(value)
    if not LIMITS[0]<=value<=LIMITS[1]:raise ValueError('prediction range')
    p,q=value.as_integer_ratio()
    if S%q:raise ValueError('coordinate')
    return p*(S//q)


class Guard:
    """Balance is in units of 1/S^2. No settlement, no next prediction."""
    def __init__(self,budget):
        self.units=Fraction(budget)*S*S
        if self.units<0:raise ValueError('negative budget')
        self.pending=None

    def issue(self,anchor,proposal):
        if self.pending is not None:raise ValueError('unsettled')
        a=scaled(anchor)
        p=scaled(proposal)
        available=self.units.numerator//self.units.denominator
        low=S-isqrt((S-a)**2+available)
        high=isqrt(a*a+available)
        q=min(high,max(low,p))
        out=q/S
        if not low<=scaled(out)<=high:out=nextafter(out,float(anchor))
        x=scaled(out)
        if not low<=x<=high or not min(a,p)<=x<=max(a,p):raise ArithmeticError('interval')
        self.pending=(a,x)
        return out

    def settle(self,value):
        if self.pending is None:raise ValueError('no prediction')
        if value is not None:
            y=Fraction(float(value))
            if not 0<=y<=1:raise ValueError('observed range')
            a,x=self.pending
            self.units-=(x-a)*(x+a-2*S*y)
            if self.units<0:raise ArithmeticError('overspent')
        self.pending=None

    def balance(self):
        return self.units/(S*S)
