"""Logit boundary controller driven by locally finite cumulative event input.

This file does not solve the self-consistent infinite-population PDE. The
implicit step differentiates a GIVEN count increment; it does not detach the
population's dependence on the boundary. Atomic jumps follow the declared
logit update, not an Euler jump in physical boundary coordinates.
"""
from dataclasses import dataclass
import math

import numpy as np
from scipy.optimize import brentq
from scipy.special import expit


@dataclass(frozen=True)
class Guard:
    lower: float = -2.
    upper: float = .8
    reset: float = .9
    reflection: float = 1.
    delay: float = 1.755
    time_constant: float = 50.
    baseline: float = -2.5
    gain: float = 5.625

    def validate(self):
        if not np.all(np.isfinite(list(self.__dict__.values()))):
            raise ValueError('All guard parameters must be finite.')
        if not self.lower<self.upper<self.reset<self.reflection:
            raise ValueError('Require lower < upper < reset < reflection.')
        if self.delay<=0 or self.time_constant<=0 or self.gain<0:
            raise ValueError('Require positive delay/time and nonnegative gain.')
        if not np.isfinite(self.width):
            raise ArithmeticError('Guard width exceeds the finite arithmetic domain.')
        if not np.nextafter(self.lower,self.upper)<self.upper:
            raise ArithmeticError('No representable floating point interior exists.')

    @property
    def width(self):
        return self.upper-self.lower


def coordinate(boundary,p):
    p.validate();b=float(boundary)
    if not np.isfinite(b) or not p.lower<b<p.upper:
        raise ValueError('Boundary must be finite and strictly inside the guard.')
    return math.log(b-p.lower)-math.log(p.upper-b)


def state(q,p):
    """q and log gaps remain authoritative if binary64 rounds b to an endpoint."""
    p.validate();q=float(q)
    if not np.isfinite(q):raise ValueError('Logit coordinate must be finite.')
    # Use the closer endpoint to avoid one avoidable subtraction cancellation.
    if q<=0:b=p.lower+p.width*float(expit(q))
    else:b=p.upper-p.width*float(expit(-q))
    logwidth=math.log(p.width)
    lowlog=logwidth-float(np.logaddexp(0.,-q))
    uplog=logwidth-float(np.logaddexp(0.,q))
    mobility=p.width*float(expit(q))*float(expit(-q))
    return {'q':q,'boundary_float':b,'log_lower_gap':lowlog,'log_upper_gap':uplog,
            'mobility':mobility,'boundary_rounded_to_endpoint':not p.lower<b<p.upper,
            'reset_gap_uniform_lower_bound':p.reset-p.upper}


def strict_boundary(q,p):
    out=state(q,p)
    if out['boundary_rounded_to_endpoint']:
        raise ArithmeticError('q is finite but no strict binary64 boundary remains; retain log gaps or use higher precision.')
    return out['boundary_float']


def renewal_count_cap(horizon,delay):
    if not np.isfinite(horizon) or horizon<0 or not np.isfinite(delay) or delay<=0:
        raise ValueError('Finite nonnegative horizon and positive delay required.')
    cap=1+horizon/delay
    if not np.isfinite(cap):raise ArithmeticError('Count cap exceeds arithmetic domain.')
    return cap


def finite_horizon_bounds(q0,horizon,p,total_count=None):
    p.validate();q0=float(q0);T=float(horizon)
    if not np.isfinite(q0) or not np.isfinite(T) or T<0:
        raise ValueError('Finite initial q and nonnegative horizon required.')
    cap=renewal_count_cap(T,p.delay) if total_count is None else float(total_count)
    if not np.isfinite(cap) or cap<0:raise ValueError('Cumulative count must be finite and nonnegative.')
    lo=q0+min(0.,p.baseline-p.upper)*T/p.time_constant
    hi=q0+(max(0.,p.baseline-p.lower)*T+p.gain*cap)/p.time_constant
    if not np.isfinite(lo) or not np.isfinite(hi):
        raise ArithmeticError('Finite-horizon q bound exceeds arithmetic domain.')
    lowstate=state(lo,p);highstate=state(hi,p)
    return {'q_lower':lo,'q_upper':hi,'count_upper':cap,
            'log_lower_gap_bound':lowstate['log_lower_gap'],
            'log_upper_gap_bound':highstate['log_upper_gap'],
            'reset_gap_uniform_lower_bound':p.reset-p.upper,
            'count_bound_source':'renewal cycle >= delay' if total_count is None else 'given cumulative count'}


def implicit_step(q0,h,count_increment,p):
    """First-order implicit drift step; exact logit count jump for h=0."""
    p.validate();q0=float(q0);h=float(h);dc=float(count_increment)
    if not all(np.isfinite(v) for v in [q0,h,dc]) or h<0 or dc<0:
        raise ValueError('Finite q, nonnegative step and nonnegative count increment required.')
    tau=p.time_constant
    shift=q0+p.gain*dc/tau
    lo=shift+h*(p.baseline-p.upper)/tau
    hi=shift+h*(p.baseline-p.lower)/tau
    if not all(np.isfinite(v) for v in [shift,lo,hi]):
        raise ArithmeticError('Step or its bracket exceeds the arithmetic domain.')
    def residual(q):
        return q-shift-h*(p.baseline-state(q,p)['boundary_float'])/tau
    if h==0:q=shift
    elif lo==hi:
        raise ArithmeticError('Implicit bracket is below floating point resolution.')
    else:
        q=brentq(residual,lo,hi,xtol=5e-15,rtol=1e-14)
    out=state(q,p);denominator=1+h*out['mobility']/tau
    out.update({'step_size':h,'count_increment':dc,'residual':residual(q),
        'implicit_denominator':denominator,
        'q_initial_derivative':1/denominator,
        'count_increment_derivative':(p.gain/tau)/denominator,
        'baseline_derivative':(h/tau)/denominator,
        'gain_derivative':(dc/tau)/denominator,
        'time_constant_derivative':-(q-q0)/(tau*denominator),
        'derivative_scope':'Given count increment only; population feedback derivative is external.'})
    return out


def exact_count_jump(q0,count_increment,p):
    return implicit_step(q0,0.,count_increment,p)


def least_cascade(q,guards,positions,population,weights,active=None):
    """Small finite-particle least-cascade primitive, not a population PDE solver.

    All particle slots count toward each population's normalization, including
    refractory particles. Input positions are frozen during the instantaneous
    cascade. At least one threshold trigger is needed for a nonempty cascade.
    """
    q=np.asarray(q,dtype=float);y=np.asarray(positions,dtype=float)
    rawpop=np.asarray(population)
    W=np.asarray(weights,dtype=float);n=len(guards)
    if q.shape!=(n,) or W.shape!=(n,n) or y.ndim!=1 or rawpop.shape!=y.shape:
        raise ValueError('Inconsistent population or particle shapes.')
    if not np.all(np.isfinite(q)) or not np.all(np.isfinite(y)) or not np.all(np.isfinite(W)):
        raise ValueError('State and weights must be finite.')
    if np.any(W<0):raise ValueError('Least-cascade primitive requires nonnegative weights.')
    if not np.all(np.isfinite(rawpop)) or np.any(rawpop!=np.floor(rawpop)):
        raise ValueError('Population indices must be finite integers.')
    pop=rawpop.astype(int)
    if np.any(pop<0) or np.any(pop>=n):raise ValueError('Population index out of range.')
    sizes=np.bincount(pop,minlength=n)
    if np.any(sizes==0):raise ValueError('Each population requires at least one particle slot.')
    if active is None:active=np.ones(len(y),dtype=bool)
    active=np.asarray(active,dtype=bool)
    if active.shape!=y.shape:raise ValueError('Active mask has the wrong shape.')
    for p in guards:p.validate()
    tau=np.array([p.time_constant for p in guards])
    boundary=np.array([strict_boundary(qi,p) for qi,p in zip(q,guards)])
    selected=active&(y<=boundary[pop])
    history=[]
    for iteration in range(len(y)+1):
        increment=np.bincount(pop[selected],minlength=n)/sizes
        qnew=q+(W@increment)/tau
        bnew=np.array([strict_boundary(qi,p) for qi,p in zip(qnew,guards)])
        next_selected=active&(y<=bnew[pop])
        if np.any(selected&~next_selected):
            raise ArithmeticError('Numerical cascade lost monotonicity.')
        history.append({'iteration':iteration,'selected':np.flatnonzero(selected).tolist(),
                        'count_increment':increment.tolist(),'boundaries':bnew.tolist()})
        if np.array_equal(next_selected,selected):
            return {'selected':np.flatnonzero(selected).tolist(),'count_increment':increment.tolist(),
                    'q_after':qnew.tolist(),'boundary_after':bnew.tolist(),'iterations':iteration+1,
                    'history':history,'rule':'Least monotone cascade; each selected active particle enters refractory once.'}
        selected=next_selected
    raise AssertionError('A monotone finite cascade failed to terminate.')
