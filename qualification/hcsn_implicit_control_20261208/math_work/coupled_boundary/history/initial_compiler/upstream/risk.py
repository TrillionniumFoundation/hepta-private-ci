"""C1 risk-plus-event value under a specified Brownian reset policy.

This is a deliberately specified reward contract, not a He--Xiong put price
and not a pure first-hit probability. The source normalization is essential.
"""
from dataclasses import dataclass
import math
import numpy as np


@dataclass(frozen=True)
class Contract:
    drift: float = -.15
    volatility: float = .6
    discount: float = .3
    boundary: float = 0.
    reset_level: float = .5
    delay: float = .05

    def __post_init__(self):
        if not np.isfinite([self.drift,self.volatility,self.discount,self.boundary,
                            self.reset_level,self.delay]).all():
            raise ValueError('Finite parameters required')
        if min(self.volatility,self.discount)<=0 or self.delay<0:
            raise ValueError('Positive volatility/discount and nonnegative delay required')
        if self.delay==0 and self.reset_level<=self.boundary:
            raise ValueError('Zero-delay reset requires a strictly positive reset gap')


def shape(argument):
    """Reverse sigmoid phi(s)=2exp(-max(s,0))-exp(-2max(s,0)), C1 globally."""
    s=np.asarray(argument,dtype=float)
    if not np.isfinite(s).all():raise ValueError('Finite arguments required')
    t=np.maximum(s,0.)
    h=np.exp(-t)
    return h*(2-h)


class SmoothRisk:
    def __init__(self,contract=Contract(),minimum_denominator=0.):
        p=contract
        if not np.isfinite(minimum_denominator) or minimum_denominator<0:
            raise ValueError('Finite nonnegative denominator floor required')
        self.contract=p
        self.root=math.hypot(p.drift,math.sqrt(2*p.discount)*p.volatility)
        self.kappa=((p.drift+self.root)/p.volatility**2 if p.drift>=0
                    else 2*p.discount/(self.root-p.drift))
        self.delta=math.exp(-p.discount*p.delay)
        self.gap=max(p.reset_level-p.boundary,0.)
        missing_hit=-math.expm1(-self.kappa*self.gap)
        self.reset_hit=math.exp(-self.kappa*self.gap)
        self.reset_shape=self.reset_hit*(2-self.reset_hit)
        # 1-delta*psi(a), avoiding cancellation at small positive reset gaps.
        self.denominator=-math.expm1(-p.discount*p.delay)+self.delta*missing_hit**2
        self.true_renewal_denominator=-math.expm1(-p.discount*p.delay)+self.delta*missing_hit
        if (not np.isfinite([self.kappa,self.denominator,self.true_renewal_denominator]).all()
                or self.denominator<=minimum_denominator or self.denominator<=0):
            raise ArithmeticError('Unresolved or inadmissible reward normalization denominator')
        self.amplitude=1/self.denominator
        if not np.isfinite(self.amplitude):raise ArithmeticError('Unrepresentable risk amplitude')

    def evaluate(self,state):
        x=np.asarray(state,dtype=float)
        if not np.isfinite(x).all():raise ValueError('Finite state required')
        p,k,d=self.contract,self.kappa,self.denominator
        y=np.maximum(x-p.boundary,0.)
        active=x>p.boundary
        h=np.exp(-k*y)
        missing=-np.expm1(-k*y)
        psi=h*(2-h)
        psi_q=-2*h*missing
        psi_k=y*psi_q
        psi_x=np.where(active,k*psi_q,0.)
        psi_xx=np.where(active,2*k*k*h*(1-2*h),0.)
        value=psi/d
        # Constant extension into the stopping region is part of the declared
        # scalarized QVI reward. Under the reset policy no time is spent there.
        source=(p.discount+p.volatility**2*k*k)*h*h/d
        ha=self.reset_hit
        psia_q=-2*ha*(-math.expm1(-k*self.gap))
        psia_k=self.gap*psia_q
        reset_active=p.reset_level>p.boundary
        psia_a=k*psia_q if reset_active else 0.
        derivatives={
            'state':psi_x/d,
            'boundary':(-psi_x+value*self.delta*(-psia_a))/d,
            'reset_level':value*self.delta*psia_a/d,
            'delay':value*(-p.discount*self.delta)*self.reset_shape/d,
        }
        k_derivatives={'drift':k/self.root,'volatility':-p.volatility*k*k/self.root,
                       'discount':1/self.root}
        for name,dk in k_derivatives.items():
            ddelta=-p.delay*self.delta if name=='discount' else 0.
            derivatives[name]=(psi_k*dk+value*(ddelta*self.reset_shape+self.delta*psia_k*dk))/d
        pure_events=h/self.true_renewal_denominator
        # Negative control: the unscaled source s_psi gives a different value.
        unscaled_value=psi+self.delta*h*self.reset_shape/self.true_renewal_denominator
        return {'risk_plus_events':value,'normalized_shape':psi,'discounted_first_hit':h,
                'state_derivative':psi_x/d,'state_second_derivative':psi_xx/d,
                'running_risk_source':source,'pure_discounted_events':pure_events,
                'unscaled_source_reset_value':unscaled_value,'derivatives':derivatives}

    def refractory_value(self,remaining):
        s=np.asarray(remaining,dtype=float)
        if not np.isfinite(s).all() or np.any(s<0) or np.any(s>self.contract.delay):
            raise ValueError('Remaining refractory time must be in [0,delay]')
        return np.exp(-self.contract.discount*s)*self.evaluate(self.contract.reset_level)['risk_plus_events']

    def unscaled_source_boundary_derivative(self):
        return -self.kappa*self.delta*self.reset_shape/self.true_renewal_denominator
