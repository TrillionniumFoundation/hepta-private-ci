"""Globally injective margin/Risk coordinates for fixed-H boundary geometry."""
from dataclasses import dataclass
import math
from pathlib import Path
import sys
import numpy as np
from scipy.optimize import brentq
BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE/'fixed_upper_cost_20261222'))
from fixed_upper import FixedUpperModel

@dataclass(frozen=True)
class Encoded:
    margin: float
    risk: float
    risk_margin_derivative: float
    risk_boundary_at_margin_derivative: float
    inverse_jacobian: tuple

@dataclass(frozen=True)
class Decoded:
    x: float
    boundary: float
    residual: float
    boundary_error_bound: float
    inverse_jacobian: tuple

class MarginRiskGeometry:
    profile='hepta.hcsn.fixed-H.margin-risk.geometry.v1'
    def __init__(self, model=None, *, cost_lower=.05, cost_upper=.8):
        self.model=FixedUpperModel() if model is None else model
        m=self.model
        if not all(math.isfinite(z) for z in (cost_lower,cost_upper)):
            raise ValueError('finite cost endpoints required')
        if not max(0.,m.minimum_cost)<cost_lower<cost_upper:
            raise ValueError('positive compatible cost interval required')
        if not 0<m.survival<1 or not m.missing>0:
            raise ValueError('resolvable finite nonzero refractory discount required')
        self.cost_lower,self.cost_upper=float(cost_lower),float(cost_upper)
        self.lower=m.solve_cost(cost_upper).boundary
        self.upper=m.solve_cost(cost_lower).boundary
        lo,hi=m.fields(self.lower),m.fields(self.upper)
        hRlo,hRhi=lo.hitting(m.reset),hi.hitting(m.reset)
        hHlo=lo.hitting(m.upper)
        self.lower_jacobian=(2*m.survival*m.missing*hi._one_minus_hitting(m.reset)*
            hRlo*(-hi.hprime_zero)*hHlo*(2-hHlo))
        amplitude_hi=m.missing/(m.missing+m.survival*hi._one_minus_hitting(m.reset)**2)
        self.spatial_slope_bound=amplitude_hi*(-m.roots[1])/2
        if not math.isfinite(self.lower_jacobian) or self.lower_jacobian<=0:
            raise ArithmeticError('positive geometry inverse lower bound unresolved')
    def configuration(self):
        return dict(profile=self.profile,physics=vars(self.model),cost_box=[self.cost_lower,self.cost_upper],
                    boundary_box=[self.lower,self.upper],lower_jacobian=self.lower_jacobian,
                    spatial_slope_bound=self.spatial_slope_bound)
    def at_margin(self, margin, boundary):
        if not all(math.isfinite(z) for z in (margin,boundary)):
            raise ValueError('finite margin/boundary required')
        if not self.lower<=boundary<=self.upper:
            raise ValueError('boundary outside declared cost box')
        m=self.model;f=m.fields(boundary);L=f.length
        dR=f._one_minus_hitting(m.reset);hR=f.hitting(m.reset);ell=-f.hprime_zero
        den=m.missing+m.survival*dR*dR
        amplitude=m.missing/den
        amplitude_b=2*m.survival*m.missing*dR*hR*ell/(den*den)
        if margin<=0:
            risk,pm,jac=amplitude,0.,amplitude_b
        else:
            position=m.upper if margin>=L else boundary+margin
            h=f.hitting(position);gap=f._one_minus_hitting(position);psi=h*(2-h)
            risk=amplitude*psi
            if margin>=L:
                pm=0.;h_boundary_at_margin=ell*h
            else:
                pm=2*amplitude*gap*f.hitting_slope(position)
                p,n=f.p,f.n;den_h=p-n*f.z
                # -partial_L h(y;L): both exponentials are scaled, no cancellation.
                h_boundary_at_margin=((p-n)*(-p*n)*
                    math.exp(n*L-p*(L-margin))*(-math.expm1((n-p)*margin))/(den_h*den_h))
            jac=amplitude_b*psi+2*amplitude*gap*h_boundary_at_margin
        if not all(math.isfinite(z) for z in (risk,pm,jac)) or jac<=0:
            raise ArithmeticError('positive finite coordinate derivative unresolved')
        inverse=((1-pm/jac,1/jac),(-pm/jac,1/jac))
        return Encoded(float(margin),risk,pm,jac,inverse)
    def encode(self,x,boundary):
        if not math.isfinite(x):raise ValueError('finite physical position required')
        return self.at_margin(x-boundary,boundary)
    def decode(self,margin,risk):
        if not all(math.isfinite(z) for z in (margin,risk)):
            raise ValueError('finite coordinate pair required')
        low=self.at_margin(margin,self.lower).risk
        high=self.at_margin(margin,self.upper).risk
        if not low<high:raise ArithmeticError('coordinate range unresolved in binary64')
        if not low<=risk<=high:raise ValueError('coordinate pair outside boundary-box image')
        def equation(boundary):return self.at_margin(margin,boundary).risk-risk
        if risk==low:boundary=self.lower
        elif risk==high:boundary=self.upper
        else:
            boundary=brentq(equation,self.lower,self.upper,xtol=5e-324,
                            rtol=4*np.finfo(float).eps,maxiter=200)
            candidates=[boundary,math.nextafter(boundary,-math.inf),math.nextafter(boundary,math.inf)]
            boundary=min((b for b in candidates if self.lower<=b<=self.upper),key=lambda b:abs(equation(b)))
        observation=self.at_margin(margin,boundary)
        residual=observation.risk-risk;x=boundary+margin
        if not math.isfinite(x):raise ArithmeticError('decoded position overflow')
        return Decoded(x,boundary,residual,abs(residual)/self.lower_jacobian,observation.inverse_jacobian)
    def perturbation_bound(self,margin_error,risk_error):
        if not all(math.isfinite(z) and z>=0 for z in (margin_error,risk_error)):
            raise ValueError('nonnegative finite coordinate errors required')
        b=(risk_error+self.spatial_slope_bound*margin_error)/self.lower_jacobian
        return dict(boundary=b,x=b+margin_error)
