"""Independent vector primal via threshold root, first-cycle values and renewal.

No upstream QVI/Lambert/smooth-risk model or derivative is imported. This
oracle evaluates the same declared Brownian contracts with a scalar boundary
root and the genuine first-hit renewal denominator for both value channels.
"""
import math

import numpy as np
from scipy.optimize import brentq, root


def _excess(z):
    if abs(z) < 1e-4:
        return z*z*(.5+z*(-1/6+z*(1/24+z*(-1/120+z/720))))
    return z+math.expm1(-z)


def local(cell, control, minimum_cost):
    p = cell.contract
    mu, sigma, r, q, a, delay = p.drift,p.volatility,p.discount,p.reward_slope,p.reset_level,p.delay
    c = float(minimum_cost+np.logaddexp(0.,control))
    root_value = math.sqrt(mu*mu+2*r*sigma*sigma)
    k = 2*r/(root_value-mu)
    delta, missing = math.exp(-r*delay), -math.expm1(-r*delay)
    offset = sigma*sigma*k/(2*r)
    target = missing*(a+offset)+r*c/q
    if target > 0:
        def equation(g):
            return missing*g+delta/k*_excess(k*g)-target
        upper = target+delta/k
        g = brentq(equation,0.,upper,xtol=2e-14,rtol=4*np.finfo(float).eps)
        b = a-g
    else:
        b = -r*c/(q*missing)-offset
    hx = np.exp(-k*np.maximum(np.asarray(cell.active_positions)-b,0.))
    ha = math.exp(-k*max(a-b,0.))
    real_denominator = 1-delta*ha
    pv_b = q*b/r+q*mu/r**2
    pv_a = q*a/r+q*mu/r**2
    aa = pv_a-ha*pv_b if a > b else 0.
    intervention = (-c+delta*aa)/real_denominator
    x = np.asarray(cell.active_positions)
    ax = np.where(x>b,q*x/r+q*mu/r**2-hx*pv_b,0.)
    ux = ax+hx*intervention
    ua = aa+ha*intervention
    call_x = ux-intervention
    psi_x, psi_a = hx*(2-hx), ha*(2-ha)
    source_amplitude = 1/(1-delta*psi_a)
    risk_cycle_x = source_amplitude*(psi_x-hx)
    risk_cycle_a = source_amplitude*(psi_a-ha)
    risk_at_event = (1+delta*risk_cycle_a)/real_denominator
    risk_x = risk_cycle_x+hx*risk_at_event
    risk_a = risk_cycle_a+ha*risk_at_event
    wait = np.exp(-r*np.asarray(cell.refractory_remaining))
    fields = np.column_stack((np.r_[call_x,wait*ua-intervention],
                              np.r_[risk_x,wait*risk_a]))
    return fields,b


def solve(cells, drive, laws, gains, links, minimum_costs):
    limits = np.array([cell.control_limit for cell in cells])
    drive, gains, links = np.asarray(drive),np.asarray(gains),np.asarray(links)

    def evaluate(u):
        fields_boundary = [local(cell,float(control),float(floor)) for cell,control,floor in zip(cells,u,minimum_costs)]
        values = np.stack([rho@pair[0] for rho,pair in zip(laws,fields_boundary)])
        boundary = np.array([pair[1] for pair in fields_boundary])
        residual = u-limits*np.tanh((drive+np.sum(gains*values,axis=1)+links@boundary)/limits)
        return residual,boundary,values

    result = root(lambda u:evaluate(u)[0],limits*np.tanh(drive/limits),method="hybr",tol=2e-11)
    residual,boundary,values = evaluate(result.x)
    if np.max(np.abs(residual)) > 3e-11 or np.any(abs(result.x)>limits+1e-12):
        raise ArithmeticError("Independent vector root did not resolve its primal residual")
    return {"control":result.x,"boundary":boundary,"observables":values,
            "residual":residual,"solver_reported_success":bool(result.success)}
