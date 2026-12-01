"""Compare desingularized Arb-price quadrature to event integration using SciPy prices."""
import json
from math import atan, cos, exp, pi, sqrt, tan
from pathlib import Path
import sys

import numpy as np
from scipy.integrate import quad, solve_ivp
from scipy.optimize import brentq

from fold_certificate import Q, field, prices, root_bracket
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"contract-edit"))
from contract_edit import smooth_contract

cell,_ = smooth_contract(0.6,premium=0.08)
RESET,REFRACTORY=0.65,0.05


def float_field(x,contract=cell):
    """Independent FP64 price implementation, including instantaneous liquidation below zero."""
    if x <= 0:
        e=0.
        d=contract.recovery_value*exp(x)
    else:
        e=contract.equity(x)/contract.boundary
        d=contract.bond(x)
    loss=(contract.amortized+contract.terminal-d)/contract.face
    return x+.1*e+.6*loss**2/(loss**2+.03**2)


def flight(u, x_start, max_time, rtol=8e-13, contract=cell):
    def zero(t,x):
        return x[0]
    zero.terminal=True
    zero.direction=-1.
    solution=solve_ivp(lambda t,x:[u-float_field(x[0],contract)],(0.,max_time),[x_start],method="DOP853",
                       rtol=rtol,atol=1e-14,events=zero)
    if not solution.success:
        raise RuntimeError(solution.message)
    hits=solution.t_events[0]
    return {"hit_time":float(hits[0]) if len(hits) else None,"final":float(solution.y[0,-1]),
            "nfev":solution.nfev}


def measure():
    crit=root_bracket()
    uc,_,curvature=field(crit)
    xc,uf,kappa=float(crit),float(uc),float(curvature)/2
    pref=pi/sqrt(kappa)
    rows=[]
    for power in range(2,8):
        delta=10.**(-power)
        delta_ball=Q(1)/10**power
        width=sqrt(delta/kappa)
        bounds=(atan(-xc/width),atan((RESET-xc)/width))
        def integrand(theta,derivative):
            x=xc+width*tan(theta)
            # Subtract two 192-bit prices before converting to double.
            denominator=float(delta_ball+field(Q(x),False)-uc)
            return width/(cos(theta)**2*denominator**(1+int(derivative)))
        def integrate(derivative):
            sections=[quad(integrand,l,r,args=(derivative,),epsabs=1e-12,epsrel=3e-12,limit=200)
                      for l,r in ((bounds[0],0.),(0.,bounds[1]))]
            return sum(t for t,_ in sections),sum(e for _,e in sections)
        tau,quadrature_error=integrate(False)
        t_prime,_=integrate(True)
        period=tau+REFRACTORY
        sim=flight(uf-delta,RESET,RESET/delta+1.)
        assert sim["hit_time"] is not None
        ode_period=sim["hit_time"]+REFRACTORY
        rel=abs(ode_period-period)/period
        assert rel<1e-7, (power,rel)
        rows.append({"delta":delta,"period":period,"ode_period":ode_period,"relative_disagreement":rel,
                     "ode_field_evaluations":sim["nfev"],"quadrature_error_estimate":quadrature_error,
                     "period_times_sqrt_delta":period*sqrt(delta),
                     "scaled_period_gap":period*sqrt(delta)/pref-1,
                     "frequency":1./period,"scaled_period_derivative":delta**1.5*t_prime,
                     "rate_derivative":-t_prime/period**2})
    above=[]
    for delta in (.001,.0001,.00001,.000001):
        u=uf+delta
        low=brentq(lambda x:float_field(x)-u,.37,xc,xtol=5e-15)
        high=brentq(lambda x:float_field(x)-u,xc,.44,xtol=5e-15)
        slope_low=float(field(Q(low))[1]); slope_high=float(field(Q(high))[1])
        above.append({"delta":delta,"unstable":low,"stable":high,
                      "stable_sensitivity":1/slope_high,"unstable_sensitivity":1/slope_low,
                      "scaled_stable_sensitivity":sqrt(delta)/slope_high,
                      "scaled_unstable_sensitivity":sqrt(delta)/slope_low})
    chosen=above[0]
    basin_u=uf+chosen["delta"]
    upper=flight(basin_u,RESET,180.)
    lower=flight(basin_u,chosen["unstable"]-.01,180.)
    assert upper["hit_time"] is None and abs(upper["final"]-chosen["stable"])<1e-9
    assert lower["hit_time"] is not None
    # Independent event integrations and explicit refractory intervals, starting from reset.
    times=[]
    t0=0.
    for _ in range(3):
        d=flight(uf-.01,RESET,100.)["hit_time"]
        assert d is not None
        event=t0+d
        times.append(event)
        t0=event+REFRACTORY
    _,h1,_=field(Q(".3"))
    (e,l),((ex,_),(lx,_))=prices.evaluate(prices.basis(Q(".3")),prices.a0)
    from threshold_edit import solve_target
    edits=[]
    for change in (Q("-.0001"),Q(".0001")):
        alpha=float(solve_target(uc+change))
        changed,_=smooth_contract(alpha,premium=.08)
        outcome=flight(uf,RESET,500.,contract=changed)
        assert (outcome["hit_time"] is not None)==(change>0)
        edits.append({"desired_fold_shift":float(change),"alpha":alpha,"unchanged_input":uf,
                      "from_reset":outcome,
                      "period_if_firing":REFRACTORY+outcome["hit_time"] if outcome["hit_time"] is not None else None})
    return {"fixed_input_onset_edits":edits,"pricing":"Exact two-smooth m=B=1 premium=0.08 alpha=0.60 contract",
            "independent_valuations":{"arb_critical":uf,"float_field_at_critical":float_field(xc),
                                      "absolute_discrepancy":abs(float_field(xc)-uf)},
            "asymptotic":{"period_coefficient":pref,"scaled_period_derivative_limit":pref/2,
                          "positive_root_sensitivity_limit":1/(2*sqrt(kappa))},
            "below_fold":rows,"above_fold":above,
            "repeated_events":{"initial":"reset at t=0, no initial refractory hold",
                               "input":uf-.01,"event_times":times,"subsequent_intervals":np.diff(times).tolist()},
            "basins_at_delta_milli":{"from_reset":upper,"from_below_unstable":lower,"after_return_to_reset":upper},
            "slope_at_x_point_three":{"leak":1.,"equity":float(ex/10),"loss_hill":float(h1-1-ex/10),
                                      "total":float(h1)}}


if __name__=="__main__":
    print(json.dumps(measure(),indent=2,allow_nan=False))
