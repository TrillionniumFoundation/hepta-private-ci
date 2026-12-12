#!/usr/bin/env python3
"""Two explicit input semantics, with audited high-precision fixed-V geometry.

This create-only scalar reference reuses the frozen smooth v3 price program.
It never constructs a tiny physical margin from a rounded boundary. Boundary
value and all nine derivatives are recomputed together by high-precision
forward mode; no finite difference or mpmath.diff is used here.
"""
from dataclasses import dataclass
from functools import lru_cache
import math

import mpmath as mp
import numpy as np

from hx_exact_reference import Parameters
from hx_price_gradient_v3 import (
    DIMENSION, NAMES, Dual, PriceProgram, equity_with_gradient as equity_v3,
)


class NumericalDomainError(ArithmeticError):
    """The explicitly audited numerical entry conditions were not met."""


@dataclass
class HPDual:
    value: object
    tangent: tuple
    context: object

    @classmethod
    def constant(cls, value, context):
        return cls(context.mpf(value), (context.mpf(0),)*len(NAMES), context)

    def other(self, value):
        return value if isinstance(value, HPDual) else self.constant(value, self.context)

    def __add__(self, value):
        other=self.other(value)
        return HPDual(self.value+other.value,
                      tuple(a+b for a,b in zip(self.tangent, other.tangent)), self.context)
    __radd__=__add__

    def __neg__(self):
        return HPDual(-self.value, tuple(-a for a in self.tangent), self.context)

    def __sub__(self, value):
        return self+-self.other(value)

    def __rsub__(self, value):
        return self.other(value)+-self

    def __mul__(self, value):
        other=self.other(value)
        return HPDual(self.value*other.value,
                      tuple(a*other.value+b*self.value
                            for a,b in zip(self.tangent, other.tangent)), self.context)
    __rmul__=__mul__

    def __truediv__(self, value):
        other=self.other(value)
        quotient=self.value/other.value
        return HPDual(quotient,
                      tuple((a-quotient*b)/other.value
                            for a,b in zip(self.tangent, other.tangent)), self.context)

    def __rtruediv__(self, value):
        return self.other(value)/self

    def exp(self):
        result=self.context.exp(self.value)
        return HPDual(result, tuple(result*a for a in self.tangent), self.context)

    def expm1(self):
        result=self.context.expm1(self.value)
        derivative=self.context.exp(self.value)
        return HPDual(result, tuple(derivative*a for a in self.tangent), self.context)

    def sqrt(self):
        result=self.context.sqrt(self.value)
        return HPDual(result, tuple(a/(2*result) for a in self.tangent), self.context)

    def cdf(self):
        ctx=self.context
        result=ctx.erfc(-self.value/ctx.sqrt(2))/2
        derivative=ctx.exp(-self.value*self.value/2)/ctx.sqrt(2*ctx.pi)
        return HPDual(result, tuple(derivative*a for a in self.tangent), ctx)


def hp_j(k, center, width):
    """Gaussian CDF moment with a differentiated removable-limit series."""
    ctx=k.context
    normal=(center/width).cdf()
    if abs(k.value)*max(ctx.mpf(1), abs(center.value), width.value)<ctx.mpf("1e-8"):
        phi=(-(center/width)*(center/width)/2).exp()/ctx.sqrt(2*ctx.pi)
        moments=[normal, center*normal+width*phi]
        for order in range(2, 26):
            moments.append(center*moments[-1]+(order-1)*width*width*moments[-2])
        term=HPDual.constant(1, ctx)
        result=HPDual.constant(0, ctx)
        for order in range(25):
            result+=term*moments[order+1]/math.factorial(order+1)
            term=term*(-k)
        return result
    tilt=(-k*center+(k*width)*(k*width)/2).exp()*(center/width-k*width).cdf()
    return (normal-tilt)/k


def _boundary_at_precision(key, digits):
    ctx=mp.mp.clone()
    ctx.dps=digits
    zero=ctx.mpf(0)
    p={}
    for index, (name, value) in enumerate(zip(NAMES, key)):
        tangent=tuple(ctx.mpf(int(index==j)) for j in range(len(NAMES)))
        p[name]=HPDual(ctx.mpf(value), tangent, ctx)
    r,delta,sigma=p["r"],p["delta"],p["sigma"]
    maturity,alpha,tax=p["maturity"],p["recovery"],p["tax"]
    q=r+p["liquidity"]
    face,coupon=p["principal"]/maturity,p["coupon"]/maturity
    variance=sigma*sigma
    drift=r-delta-variance/2
    root_r=(drift*drift+2*r*variance).sqrt()
    root_q=(drift*drift+2*q*variance).sqrt()
    pos,gamma=(root_r-drift)/variance,(root_r+drift)/variance
    a,zq=drift/variance,root_q/variance
    width=sigma*maturity.sqrt()
    fi=hp_j(pos,-drift*maturity,width)+hp_j(pos+2*a,drift*maturity,width)
    gi=(hp_j(pos+a-zq,-root_q*maturity,width)
        +hp_j(pos+a+zq,root_q*maturity,width))
    aa=(1-tax)*p["coupon"]-(-q*maturity).expm1()*(face-coupon/q)
    bb=(-q*maturity).exp()*(face-coupon/q)
    boundary=(aa/pos+bb*fi+coupon/q*gi)/(variance*(gamma+1)/2+alpha/maturity*gi)
    if not (ctx.isfinite(boundary.value) and boundary.value>zero
            and all(ctx.isfinite(v) for v in boundary.tangent)):
        raise NumericalDomainError("High-precision boundary or derivative is nonfinite/nonpositive")
    return boundary,ctx


@dataclass(frozen=True)
class BoundaryAudit:
    key: tuple
    boundary: object
    gradient: tuple
    value_consistency: str
    gradient_consistency: tuple
    boundary_96digits: str
    gradient_96digits: tuple


@lru_cache(maxsize=128)
def _cached_boundary(key):
    low,_=_boundary_at_precision(key,64)
    high,ctx=_boundary_at_precision(key,96)
    errors=[abs(high.value-ctx.mpf(low.value))/(1+abs(high.value))]
    errors.extend(abs(a-ctx.mpf(b))/(1+abs(a))
                  for a,b in zip(high.tangent,low.tangent))
    if max(errors)>ctx.mpf("1e-45"):
        raise NumericalDomainError("Boundary 64/96-digit consistency failed normalized 1e-45")
    return BoundaryAudit(
        key=key,boundary=high.value,gradient=high.tangent,
        value_consistency=ctx.nstr(errors[0],30),
        gradient_consistency=tuple(ctx.nstr(v,30) for v in errors[1:]),
        boundary_96digits=ctx.nstr(high.value,100),
        gradient_96digits=tuple(ctx.nstr(v,100) for v in high.tangent),
    )


def high_precision_boundary(parameters):
    """Return an auditable cached boundary and its nine forward sensitivities."""
    parameters.validate()
    return _cached_boundary(tuple(float(getattr(parameters,name)) for name in NAMES))


def clear_boundary_cache():
    _cached_boundary.cache_clear()


def boundary_cache_info():
    return _cached_boundary.cache_info()._asdict()


def equity_with_gradient(parameters, *, log_margin=None, physical_value=None):
    """Preserve fixed-x versus fixed-V derivatives as distinct API semantics.

    Explicit x is the fast neural-state entry. Fixed V always uses the audited
    high-precision boundary geometry. The returned float boundary is only
    informational; it is never used to reconstruct that tiny margin.
    """
    if (log_margin is None)==(physical_value is None):
        raise ValueError("Supply exactly one of log_margin or physical_value")
    if log_margin is not None:
        result=equity_v3(parameters,log_margin=log_margin)
        result.update(
            numerical_entry="explicit_margin_float64",
            precision_scope="frozen v3 smooth numerical price with x supplied independently",
        )
        return result
    if not (math.isfinite(physical_value) and physical_value>0):
        raise ValueError("Physical value must be finite and positive")
    audit=high_precision_boundary(parameters)
    ctx=mp.mp.clone()
    ctx.dps=96
    value=ctx.mpf(float(physical_value))
    boundary=ctx.mpf(audit.boundary)
    # This calculation must precede conversion to binary64.
    margin=ctx.log1p((value-boundary)/boundary)
    if margin!=0 and abs(margin)<ctx.mpf("1e-30"):
        raise NumericalDomainError("Nonzero fixed-V margin below audited floor 1e-30")
    program=PriceProgram(parameters)
    b_gradient=np.array([float(v) for v in audit.gradient]+[0.])
    program.boundary=Dual(float(boundary),b_gradient)
    program.recovery=(program.p["recovery"]*program.boundary/program.p["maturity"])
    tangent=np.array([float(-ctx.mpf(v)/boundary) for v in audit.gradient]
                     +[float(1/value)])
    x=Dual(float(margin),tangent)
    price,region=program.equity(x)
    if not (math.isfinite(price.value) and np.isfinite(price.tangent).all()):
        raise NumericalDomainError("Nonfinite price or derivative")
    return {
        "price":price.value,
        "parameter_gradient":dict(zip(NAMES,map(float,price.tangent[:-1]))),
        "input_derivative":float(price.tangent[-1]),
        "log_margin_derivative":float(price.tangent[-1]*physical_value),
        "input_semantic":"fixed_physical_value",
        "actual_log_margin":x.value,
        "margin_96digits":ctx.nstr(margin,100),
        "boundary":program.boundary.value,
        "boundary_gradient":dict(zip(NAMES,map(float,program.boundary.tangent[:-1]))),
        "boundary_96digits":audit.boundary_96digits,
        "boundary_gradient_96digits":dict(zip(NAMES,audit.gradient_96digits)),
        "boundary_precision_audit":{
            "digits":[64,96],"normalization":"1+abs(96-digit result)",
            "value_discrepancy":audit.value_consistency,
            "gradient_discrepancy":dict(zip(NAMES,audit.gradient_consistency)),
            "rejection_threshold":"1e-45",
            "is_interval_certificate":False,
        },
        "smooth_cutoff":program.cutoff.value,
        "region":region,
        "boundary_cash":(program.p["delta"]*program.boundary
                         +program.recovery-program.overhead).value,
        "admissibility":"not inferred from positivity of the smooth-fit root",
        "numerical_entry":"fixed_V_high_precision_geometry",
        "precision_scope":"96-digit x and b_theta/b; float64 full smooth price map",
    }
