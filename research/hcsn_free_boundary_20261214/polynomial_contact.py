"""Research FP64 candidate: closed boundary and Taylor channel approximation.

Degree 16 admits [-.08,.08]; degree 32 admits [-.1,.3]. This separate candidate
does not replace the old API. Truncation/rounding proofs and device qualification
must be distinguished from finite sampled comparisons.
"""
import math
from pathlib import Path
import sys

import torch

KERNEL = Path(__file__).resolve().parents[2] / "tools/hcsn/native_contact_20261213/tensor_kernel.py"
sys.path.insert(0, str(KERNEL.parent))
from tensor_kernel import LOWER, UPPER, _cdf, _require, _tensor_contract


def closed_model(parameters):
    _tensor_contract(parameters)
    if parameters.ndim < 1 or parameters.shape[-1] != 8 or not parameters.numel():
        raise ValueError("expected nonempty [...,8] physical parameters")
    _require(torch.isfinite(parameters) & (parameters >= parameters.new_tensor(LOWER))
             & (parameters <= parameters.new_tensor(UPPER)), "physical profile")
    r, delta, tax, coupon, principal, sigma, liquidity, maturity = parameters.unbind(-1)
    s2, rate = sigma.square(), r+liquidity
    a = (r-delta-s2/2)/s2
    z, h = torch.sqrt(a.square()+2*r/s2), torch.sqrt(a.square()+2*rate/s2)
    gamma = z+a
    eta, scale = 2*r/(s2*gamma), sigma*torch.sqrt(maturity)
    p, w = principal/maturity, coupon/(maturity*rate)
    d = torch.exp(-rate*maturity)*(p-w)
    flow = coupon-torch.expm1(-rate*maturity)*(p-w)
    equity_flow = (1-tax)*coupon-torch.expm1(-rate*maturity)*(p-w)
    def tail(root, y, equal=False):
        scaled = root*scale
        factor = _cdf(-scaled)*torch.exp(.5*(root-y)*(root+y)*scale.square())
        first = (_cdf(y*scale)-factor)/(root+y)
        if equal:
            second = scale*torch.exp(-.5*scaled.square())/math.sqrt(2*math.pi)-root*scale.square()*_cdf(-scaled)
        else:
            second = (_cdf(-y*scale)-factor)/(root-y)
        return first+second
    ur, tr, uq, tq = tail(z,a), tail(z,h), tail(h,a), tail(h,h,equal=True)
    recovery = (flow/(h-a)+d*uq+w*tq)/(.5*s2*(1+h+a)+tq/maturity)
    boundary = (equity_flow/eta+d*ur+(w-recovery/maturity)*tr)*2/(s2*(gamma+1))
    alpha, infinity = recovery/boundary, flow/rate
    tolerance = 64*torch.finfo(parameters.dtype).eps*(1+boundary.abs()+recovery.abs()+principal+coupon)
    constraints = torch.stack((boundary-recovery,recovery,infinity,p-recovery/maturity,
        w-recovery/maturity,p-recovery/maturity+(1-tax)*coupon-delta*boundary,
        p-recovery/maturity+coupon-(liquidity+delta)*recovery),-1)
    _require(torch.isfinite(constraints) & (constraints > tolerance[...,None]), "contact inequalities")
    empty = parameters.new_empty(0)
    return (boundary,alpha,recovery,infinity,a,z,h,s2,scale,p,w,d,
            delta,tax,coupon,maturity,empty,empty)


def prepare(parameters, degree=32):
    if degree not in (16,32):
        raise ValueError("only separately declared degree profiles are admitted")
    model = closed_model(parameters)
    boundary, _, recovery, _, a, _, h, s2, scale, p, w, d, delta, tax, coupon, maturity = model[:16]
    r, rate = parameters[...,0], parameters[...,0]+parameters[...,6]
    zero = torch.zeros_like(a)
    exponent = torch.stack((zero,-2*a,-a+h,-a-h),-1)
    c = torch.stack((-a*scale,a*scale,-h*scale,h*scale),-1)
    b = -1/scale[...,None]
    g = _cdf(c)
    density = b*torch.exp(-.5*c.square())/math.sqrt(2*math.pi)
    previous_density = torch.zeros_like(density)
    density_linear = exponent-c*b
    weights = torch.stack((-d,-d,recovery/maturity-w,recovery/maturity-w),-1)
    bonds = [(weights*g).sum(-1)+w+d]
    # g'=k*g+b*phi(c)*exp((k-c*b)x-b^2*x^2/2).
    for order in range(1,degree-1):
        g = (exponent*g+density)/order
        density, previous_density = ((density_linear*density-b.square()*previous_density)/order,density)
        bonds.append((weights*g).sum(-1))
    equity, debt = [zero,zero], [recovery,recovery]
    exp_coefficient = torch.ones_like(a)
    for order in range(degree-1):
        if order:
            exp_coefficient = exp_coefficient/order
        equity_source = delta*boundary*exp_coefficient+bonds[order]
        debt_source = -bonds[order]
        if order == 0:
            equity_source = equity_source-((1-tax)*coupon+p)
            debt_source = debt_source+coupon+p
        denominator = .5*s2*(order+2)*(order+1)
        equity.append((r*equity[order]-s2*a*(order+1)*equity[order+1]-equity_source)/denominator)
        debt.append((rate*debt[order]-s2*a*(order+1)*debt[order+1]-debt_source)/denominator)
    return (*model,torch.stack(equity,-1)/boundary[...,None],torch.stack(debt,-1),degree)


def channels(model, margin):
    _tensor_contract(margin)
    degree = model[-1]
    low, high = (-.08,.08) if degree == 16 else (-.1,.3)
    if not margin.numel():
        raise ValueError("empty margins")
    _require(torch.isfinite(margin) & (margin >= low) & (margin <= high), "Taylor margin profile")
    boundary, alpha, recovery, infinity = model[:4]
    positive = torch.clamp_min(margin,0)
    a_coefficients, m_coefficients = model[-3:-1]
    call = a_coefficients[...,-1]+torch.zeros_like(margin)
    for order in range(degree-1,1,-1):
        call = call*positive+a_coefficients[...,order]
    call = call*positive.square()
    debt = m_coefficients[...,-1]+torch.zeros_like(margin)
    for order in range(degree-1,-1,-1):
        debt = debt*positive+m_coefficients[...,order]
    call = torch.where(margin <= 0,torch.zeros_like(margin),call)
    debt = torch.where(margin <= 0,recovery*torch.exp(margin),debt)
    output = torch.stack(torch.broadcast_tensors(boundary,alpha,call,1-debt/infinity),-1)
    _require(torch.isfinite(output), "nonfinite Taylor output")
    return output


def contact_values(coordinates, degree=32):
    if coordinates.ndim < 1 or coordinates.shape[-1] != 9:
        raise ValueError("expected [...,9] coordinates")
    return channels(prepare(coordinates[...,:8],degree),coordinates[...,8])
