#!/usr/bin/env python3
"""Full finite-maturity equity sensitivities by forward-mode differentiation.

Separate from frozen v1/v2. This differentiates the entire smooth numerical
price evaluator, not only its boundary. Explicit J partials and the validated
boundary gradient are reused. It is not gradient-free optimization.
"""
from dataclasses import asdict, dataclass
import math

import numpy as np
from scipy.special import log_ndtr

from hx_exact_reference import (
    Parameters, boundary_with_gradient, cdf_integral, cdf_integral_partials,
)

NAMES=tuple(Parameters.__dataclass_fields__)
DIMENSION=len(NAMES)+1


@dataclass
class Dual:
    value: float
    tangent: np.ndarray

    @classmethod
    def constant(cls,x):
        return cls(float(x),np.zeros(DIMENSION))

    def coerce(self,x):
        return x if isinstance(x,Dual) else self.constant(x)

    def __add__(self,x):
        other=self.coerce(x)
        return Dual(self.value+other.value,self.tangent+other.tangent)
    __radd__=__add__

    def __neg__(self):
        return Dual(-self.value,-self.tangent)

    def __sub__(self,x):
        return self+-self.coerce(x)

    def __rsub__(self,x):
        return self.coerce(x)+-self

    def __mul__(self,x):
        other=self.coerce(x)
        return Dual(self.value*other.value,self.tangent*other.value+other.tangent*self.value)
    __rmul__=__mul__

    def __truediv__(self,x):
        other=self.coerce(x)
        result=self.value/other.value
        return Dual(result,(self.tangent-result*other.tangent)/other.value)

    def __rtruediv__(self,x):
        return self.coerce(x)/self

    def exp(self):
        result=math.exp(self.value)
        return Dual(result,result*self.tangent)

    def expm1(self):
        return Dual(math.expm1(self.value),math.exp(self.value)*self.tangent)

    def log1p(self):
        return Dual(math.log1p(self.value),self.tangent/(1+self.value))

    def sqrt(self):
        result=math.sqrt(self.value)
        return Dual(result,self.tangent/(2*result))

    def logcdf(self):
        value=float(log_ndtr(self.value))
        ratio=math.exp(-.5*self.value*self.value-.5*math.log(2*math.pi)-value)
        return Dual(value,ratio*self.tangent)


def j_integral(k,center,width):
    value=cdf_integral(k.value,center.value,width.value)
    dk,dc,dh=cdf_integral_partials(k.value,center.value,width.value)
    return Dual(value,dk*k.tangent+dc*center.tangent+dh*width.tangent)


def compensated_sum(items):
    items=list(items)
    return Dual(math.fsum(x.value for x in items),
                np.array([math.fsum(x.tangent[i] for x in items) for i in range(DIMENSION)]))


class PriceProgram:
    def __init__(self,parameters):
        parameters.validate()
        eye=np.eye(DIMENSION)
        self.p={name:Dual(getattr(parameters,name),eye[i]) for i,name in enumerate(NAMES)}
        p=self.p
        self.variance=p["sigma"]*p["sigma"]
        self.drift=p["r"]-p["delta"]-.5*self.variance
        self.q=p["r"]+p["liquidity"]
        root=(self.drift*self.drift+2*self.variance*p["r"]).sqrt()
        self.pos=(root-self.drift)/self.variance
        self.neg=(-root-self.drift)/self.variance
        self.scale=root
        self.width=p["sigma"]*p["maturity"].sqrt()
        value,gradient=boundary_with_gradient(parameters)
        self.boundary=Dual(value,np.array([gradient[name] for name in NAMES]+[0.]))
        self.coupon=p["coupon"]/p["maturity"]
        self.face=p["principal"]/p["maturity"]
        self.amortized=self.coupon/self.q
        self.terminal=(self.face-self.amortized)*(-self.q*p["maturity"]).exp()
        self.overhead=(1-p["tax"])*p["coupon"]+self.face
        self.fixed_cash=self.amortized+self.terminal-self.overhead
        self.recovery=p["recovery"]*self.boundary/p["maturity"]
        self.cutoff=1/(50+10/self.width+10*(self.pos-self.neg))

    def terms(self,discount):
        discount=self.q.coerce(discount)
        if discount.value==0 and not np.any(discount.tangent):
            # Algebraic reflection formula avoids differentiating abs(drift)
            # at zero drift; the zero-discount transform is smooth there.
            return ((Dual.constant(0.),-self.drift*self.p["maturity"]),
                    (-2*self.drift/self.variance,self.drift*self.p["maturity"]))
        root=(self.drift*self.drift+2*self.variance*discount).sqrt()
        pos=(root-self.drift)/self.variance
        neg=(-root-self.drift)/self.variance
        return ((pos,-root*self.p["maturity"]),(neg,root*self.p["maturity"]))

    def passage(self,x,discount):
        return compensated_sum(
            (power*x+((center-x)/self.width).logcdf()).exp()
            for power,center in self.terms(discount)
        )

    def cash(self,x):
        boundary_cash=self.p["delta"]*self.boundary+self.recovery-self.overhead
        return (boundary_cash+self.p["delta"]*self.boundary*x.expm1()
                +self.terminal*(1-self.passage(x,0.))
                +(self.recovery-self.amortized)*(self.passage(x,self.q)-1))

    def local(self,x):
        nodes=(
            (-.9602898564975363,.1012285362903763),
            (-.7966664774136267,.2223810344533745),
            (-.5255324099163290,.3137066458778873),
            (-.1834346424956498,.3626837833783620),
            ( .1834346424956498,.3626837833783620),
            ( .5255324099163290,.3137066458778873),
            ( .7966664774136267,.2223810344533745),
            ( .9602898564975363,.1012285362903763),
        )
        values=[]
        for node,weight in nodes:
            fraction=.5*(1+node)
            y=x*fraction
            distance=x*(1-fraction)
            kernel=-(self.neg*distance).exp()*((self.pos-self.neg)*distance).expm1()
            values.append(weight*kernel*self.cash(y))
        return .5*x*compensated_sum(values)/self.scale

    def power_resolvent(self,x,power):
        factor=(power*x).exp()
        upper=factor/(self.pos-power)
        lower=-factor*((self.neg-power)*x).expm1()/(power-self.neg)
        return upper+lower

    def passage_resolvent(self,x,discount):
        values=[]
        for power,center in self.terms(discount):
            factor=(power*x).exp()
            values.extend((
                factor*j_integral(self.pos-power,center-x,self.width),
                (self.neg*x).exp()*j_integral(self.neg-power,center,self.width),
                -factor*j_integral(self.neg-power,center-x,self.width),
            ))
        return compensated_sum(values)

    def closed(self,x):
        return (
            self.p["delta"]*self.boundary*self.power_resolvent(x,1.)
            +self.fixed_cash*self.power_resolvent(x,0.)
            -self.terminal*self.passage_resolvent(x,0.)
            +(self.recovery-self.amortized)*self.passage_resolvent(x,self.q)
        )/self.scale

    def equity(self,x):
        if x.value<=0:
            return Dual.constant(0.),"stopping_extension"
        lower=.5*self.cutoff
        if x.value<=lower.value:
            return self.local(x),"local"
        if x.value>=self.cutoff.value:
            return self.closed(x),"closed"
        u=(x-lower)/(self.cutoff-lower)
        weight=u*u*u*(10+u*(-15+6*u))
        local=self.local(x)
        return local+weight*(self.closed(x)-local),"blend"


def equity_with_gradient(parameters,*,log_margin=None,physical_value=None):
    """Return price, nine total derivatives, and the explicit input derivative.

    Exactly one input is supplied. The fixed-V derivative includes the change
    in x=log(V/b(theta)); fixed-log-margin treats x as an independent input.
    This routine does not equate a positive root with optimal admissibility.
    """
    if (log_margin is None)==(physical_value is None):
        raise ValueError("Supply exactly one of log_margin or physical_value")
    program=PriceProgram(parameters)
    input_tangent=np.zeros(DIMENSION)
    input_tangent[-1]=1.
    if physical_value is not None:
        if not (math.isfinite(physical_value) and physical_value>0):
            raise ValueError("Physical value must be finite and positive")
        value=Dual(float(physical_value),input_tangent)
        x=((value-program.boundary)/program.boundary).log1p()
        semantic="fixed_physical_value"
    else:
        if not math.isfinite(log_margin):
            raise ValueError("Log margin must be finite")
        x=Dual(float(log_margin),input_tangent)
        semantic="fixed_log_margin"
    price,region=program.equity(x)
    if not (math.isfinite(price.value) and np.isfinite(price.tangent).all()):
        raise ArithmeticError("Non-finite price or derivative")
    ex=price.tangent[-1] if physical_value is None else price.tangent[-1]*physical_value
    return {
        "price":price.value,
        "parameter_gradient":dict(zip(NAMES,map(float,price.tangent[:-1]))),
        "input_derivative":float(price.tangent[-1]),
        "log_margin_derivative":float(ex),
        "input_semantic":semantic,
        "actual_log_margin":x.value,
        "boundary":program.boundary.value,
        "boundary_gradient":dict(zip(NAMES,map(float,program.boundary.tangent[:-1]))),
        "smooth_cutoff":program.cutoff.value,
        "region":region,
        "boundary_cash":(program.p["delta"]*program.boundary+program.recovery-program.overhead).value,
        "admissibility":"not inferred from positivity of the smooth-fit root",
    }
