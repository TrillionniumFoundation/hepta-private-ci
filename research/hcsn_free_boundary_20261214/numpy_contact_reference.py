"""Bounded NumPy reference for real and complex-step contact evaluations.

This diagnostic implementation is independent of the Torch execution path.
Complex inputs use the analytic continuation of the selected real-side formula;
they are derivative probes, not admitted physical inputs or complex neurons.
"""
import math
import numpy as np
from scipy.special import erfc


CENTER = np.array([.08, .02, .27, 6.390000000000001, 61.68, .23, .035, 1.])
LOWER = np.array([.0795, .0198, .268, 6.36, 61.5, .228, .0345, .995])
UPPER = np.array([.0805, .0202, .272, 6.42, 61.86, .232, .0355, 1.005])


def cdf(x):
    return .5 * erfc(-x / math.sqrt(2))


def closed_model(parameters):
    parameters = np.asarray(parameters)
    if parameters.shape[-1] != 8 or not np.all(np.isfinite(parameters)):
        raise ValueError("finite [...,8] parameters required")
    if np.any(parameters.real < LOWER) or np.any(parameters.real > UPPER):
        raise ValueError("physical box")
    r, delta, tax, coupon, principal, sigma, liquidity, maturity = np.moveaxis(parameters, -1, 0)
    s2, rate = sigma*sigma, r+liquidity
    a = (r-delta-s2/2)/s2
    z, h = np.sqrt(a*a+2*r/s2), np.sqrt(a*a+2*rate/s2)
    gamma = z+a
    eta, scale = 2*r/(s2*gamma), sigma*np.sqrt(maturity)
    p, w = principal/maturity, coupon/(maturity*rate)
    d = np.exp(-rate*maturity)*(p-w)
    flow = coupon-np.expm1(-rate*maturity)*(p-w)
    equity_flow = (1-tax)*coupon-np.expm1(-rate*maturity)*(p-w)

    def tail(root, y, equal=False):
        scaled = root*scale
        factor = cdf(-scaled)*np.exp(.5*(root-y)*(root+y)*scale*scale)
        first = (cdf(y*scale)-factor)/(root+y)
        if equal:
            second = scale*np.exp(-.5*scaled*scaled)/math.sqrt(2*math.pi)-root*scale*scale*cdf(-scaled)
        else:
            second = (cdf(-y*scale)-factor)/(root-y)
        return first+second

    ur, tr, uq, tq = tail(z, a), tail(z, h), tail(h, a), tail(h, h, True)
    recovery = (flow/(h-a)+d*uq+w*tq)/(.5*s2*(1+h+a)+tq/maturity)
    boundary = (equity_flow/eta+d*ur+(w-recovery/maturity)*tr)*2/(s2*(gamma+1))
    infinity = flow/rate
    constraints = np.stack((boundary-recovery, recovery, infinity, p-recovery/maturity,
        w-recovery/maturity, p-recovery/maturity+(1-tax)*coupon-delta*boundary,
        p-recovery/maturity+coupon-(liquidity+delta)*recovery), -1)
    tolerance = 64*np.finfo(float).eps*(1+abs(boundary.real)+abs(recovery.real)+principal.real+coupon.real)
    if np.any(constraints.real <= tolerance[..., None]) or not np.all(np.isfinite(constraints)):
        raise ValueError("contact inequalities")
    return (boundary, recovery/boundary, recovery, infinity, a, z, h, s2,
            scale, p, w, d, delta, tax, coupon, maturity)


def prepare(parameters, degree=16):
    if degree != 16:
        raise ValueError("this diagnostic freezes degree16")
    model = closed_model(parameters)
    boundary, _, recovery, _, a, _, h, s2, scale, p, w, d, delta, tax, coupon, maturity = model
    r, rate = parameters[..., 0], parameters[..., 0]+parameters[..., 6]
    zero = np.zeros_like(a)
    exponent = np.stack((zero, -2*a, -a+h, -a-h), -1)
    c = np.stack((-a*scale, a*scale, -h*scale, h*scale), -1)
    b = -1/scale[..., None]
    g = cdf(c)
    density = b*np.exp(-.5*c*c)/math.sqrt(2*math.pi)
    previous_density = np.zeros_like(density)
    density_linear = exponent-c*b
    weights = np.stack((-d, -d, recovery/maturity-w, recovery/maturity-w), -1)
    bonds = [(weights*g).sum(-1)+w+d]
    for order in range(1, degree-1):
        g = (exponent*g+density)/order
        density, previous_density = ((density_linear*density-b*b*previous_density)/order, density)
        bonds.append((weights*g).sum(-1))
    equity, debt = [zero, zero], [recovery, recovery]
    exp_coefficient = np.ones_like(a)
    for order in range(degree-1):
        if order:
            exp_coefficient = exp_coefficient/order
        source_a = delta*boundary*exp_coefficient+bonds[order]
        source_m = -bonds[order]
        if order == 0:
            source_a = source_a-((1-tax)*coupon+p)
            source_m = source_m+coupon+p
        denominator = .5*s2*(order+2)*(order+1)
        equity.append((r*equity[order]-s2*a*(order+1)*equity[order+1]-source_a)/denominator)
        debt.append((rate*debt[order]-s2*a*(order+1)*debt[order+1]-source_m)/denominator)
    return (*model, np.stack(equity, -1)/boundary[..., None], np.stack(debt, -1))


def horner(coefficients, x):
    result = coefficients[..., -1]+np.zeros_like(x)
    for order in range(coefficients.shape[-1]-2, -1, -1):
        result = result*x+coefficients[..., order]
    return result


def channels(model, margin):
    margin = np.asarray(margin)
    if not np.all(np.isfinite(margin)) or np.any(abs(margin.real) > .08):
        raise ValueError("degree16 margin box")
    active = margin.real > 0
    positive = np.where(active, margin, 0)
    call = horner(model[-2][..., 2:], positive)*positive*positive
    debt = horner(model[-1], positive)
    debt = np.where(active, debt, model[2]*np.exp(margin))
    return np.stack(np.broadcast_arrays(model[0], model[1], call, 1-debt/model[3]), -1)


def physical(liquidity):
    liquidity = np.asarray(liquidity)
    parameters = np.broadcast_to(CENTER, liquidity.shape+(8,)).astype(np.result_type(liquidity, float)).copy()
    parameters[..., 6] = liquidity
    return parameters
