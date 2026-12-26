"""Batched eager tensor realization of the bounded dual-contact reference.

All pricing arithmetic and autograd stay on the input device. Only CPU float64
has been qualified; CUDA uses the same tensor operations but needs its own run.
The strict data-dependent guards synchronize scalar status on CUDA. Both
channels are C1 across zero; a mathematical Hessian there is generally absent.
Numerical evaluation still uses 16-point Gauss-Legendre quadrature.
"""
import math

import torch

LOWER = [.0795, .0198, .268, 6.36, 61.5, .228, .0345, .995]
UPPER = [.0805, .0202, .272, 6.42, 61.86, .232, .0355, 1.005]
_NODES = [.09501250983763744, .2816035507792589, .45801677765722737,
          .6178762444026438, .755404408355003, .8656312023878318,
          .9445750230732326, .9894009349916499]
_WEIGHTS = [.1894506104550685, .1826034150449236, .16915651939500254,
            .14959598881657673, .12462897125553403, .09515851168249279,
            .06225352393864789, .027152459411754095]


def _require(condition, message):
    if not bool(condition.all()):
        raise ValueError(message)


def _tensor_contract(value):
    if value.dtype != torch.float64 or value.device.type not in ("cpu", "cuda"):
        raise ValueError("contact tensor inputs require float64 on CPU or CUDA")


def _cdf(value):
    return .5 * torch.special.erfc(-value / math.sqrt(2))


def _model(parameters):
    _tensor_contract(parameters)
    if parameters.ndim < 1 or parameters.shape[-1] != 8 or not parameters.numel():
        raise ValueError("expected nonempty [..., 8] free physical parameters")
    _require(torch.isfinite(parameters) & (parameters >= parameters.new_tensor(LOWER))
             & (parameters <= parameters.new_tensor(UPPER)), "physical parameter outside dual-contact profile")
    r, delta, tax, coupon, principal, sigma, liquidity, maturity = parameters.unbind(-1)
    positive, half_weights = parameters.new_tensor(_NODES), parameters.new_tensor(_WEIGHTS) / 2
    nodes = torch.cat(((1-positive)/2, (1+positive)/2))
    weights = torch.cat((half_weights, half_weights))
    s2, rate = sigma.square(), r+liquidity
    a = (r-delta-s2/2)/s2
    z, h = torch.sqrt(a.square()+2*r/s2), torch.sqrt(a.square()+2*rate/s2)
    gamma = z+a
    eta = 2*r/(s2*gamma)
    scale = sigma*torch.sqrt(maturity)
    p, w = principal/maturity, coupon/(maturity*rate)
    d = torch.exp(-rate*maturity)*(p-w)
    l = (1-tax)*coupon-torch.expm1(-rate*maturity)*(p-w)
    s_flow = coupon-torch.expm1(-rate*maturity)*(p-w)

    def tail(root, y):
        endpoints = torch.stack((y, -y), -1)
        root, scale_q = root[..., None, None], scale[..., None, None]
        at = -root + nodes*(root+endpoints[..., None])
        argument = at*scale_q
        density = torch.exp(-.5*argument.square())/math.sqrt(2*math.pi)
        integrand = scale_q*density + at*scale_q.square()*_cdf(-root*scale_q)*torch.exp(
            .5*(root-at)*(root+at)*scale_q.square())
        return (integrand*weights).sum(dim=(-1, -2))

    ur, tr, uq, tq = tail(z,a), tail(z,h), tail(h,a), tail(h,h)
    recovery = (s_flow/(h-a)+d*uq+w*tq)/(.5*s2*(1+h+a)+tq/maturity)
    boundary = (l/eta+d*ur+(w-recovery/maturity)*tr)*2/(s2*(gamma+1))
    alpha, infinity = recovery/boundary, s_flow/rate
    tolerance = 64*torch.finfo(parameters.dtype).eps*(1+boundary.abs()+recovery.abs()+principal+coupon)
    constraints = torch.stack((boundary-recovery, recovery, infinity, p-recovery/maturity,
        w-recovery/maturity, p-recovery/maturity+(1-tax)*coupon-delta*boundary,
        p-recovery/maturity+coupon-(liquidity+delta)*recovery), -1)
    _require(torch.isfinite(constraints) & (constraints > tolerance[..., None]),
             "dual-contact sufficient inequalities failed")
    return (boundary, alpha, recovery, infinity, a, z, h, s2, scale, p, w, d,
            delta, tax, coupon, maturity, nodes, weights)


def _channels(model, x):
    _tensor_contract(x)
    if not x.numel():
        raise ValueError("expected a nonempty log-margin tensor")
    _require(torch.isfinite(x) & (x >= -.1) & (x <= .3), "log-margin outside [-0.1, 0.3]")
    (boundary, alpha, recovery, infinity, a, z, h, s2, scale, p, w, d,
     delta, tax, coupon, maturity, nodes, weights) = model
    positive = torch.clamp_min(x, 0)
    at = positive[..., None]*nodes
    gap = positive[..., None]-at
    aq, hq, sq = a[..., None], h[..., None], scale[..., None]
    f = _cdf(-at/sq-aq*sq)+torch.exp(-2*aq*at)*_cdf(-at/sq+aq*sq)
    g = torch.exp((-aq+hq)*at)*_cdf(-at/sq-hq*sq)+torch.exp((-aq-hq)*at)*_cdf(-at/sq+hq*sq)
    bond = w[..., None]+d[..., None]*(1-f)+(recovery/maturity-w)[..., None]*g
    flow = (delta*boundary)[..., None]*torch.exp(at)-((1-tax)*coupon+p)[..., None]+bond
    eq_kernel = torch.exp(-(z+a)[..., None]*gap)*torch.expm1(2*z[..., None]*gap)
    equity = -positive/(z*s2)*(eq_kernel*flow*weights).sum(-1)
    decay = torch.exp(-(h+a)*positive)
    debt_kernel = torch.exp(-(h+a)[..., None]*gap)*torch.expm1(2*h[..., None]*gap)
    debt = recovery*decay+recovery*(1+h+a)/(2*h)*decay*torch.expm1(2*h*positive)
    debt -= positive/(h*s2)*(debt_kernel*((coupon+p)[..., None]-bond)*weights).sum(-1)
    equity = torch.where(x <= 0, torch.zeros_like(x), equity)
    debt = torch.where(x <= 0, recovery*torch.exp(x), debt)
    output = torch.stack(torch.broadcast_tensors(boundary, alpha, equity/boundary, 1-debt/infinity), -1)
    _require(torch.isfinite(output), "nonfinite contact tensor output")
    return output


def contact_values(coordinates):
    """Input [...,9] -> [...,4], with all physical and state autograd paths."""
    _tensor_contract(coordinates)
    if coordinates.ndim < 1 or coordinates.shape[-1] != 9 or not coordinates.numel():
        raise ValueError("expected nonempty [...,9] contact coordinates")
    return _channels(_model(coordinates[..., :8]), coordinates[..., 8])


def asset_values(parameters, assets):
    """Broadcast free parameters [...,8] and V; include endogenous B/alpha chains.

    Shared physical parameters are evaluated once before broadcasting margins.
    The returned first derivatives are two-sided at V=B inside the local box.
    """
    _tensor_contract(assets)
    if parameters.device != assets.device:
        raise ValueError("physical parameters and assets must share a device")
    _require(torch.isfinite(assets) & (assets > 0), "assets must be finite and positive")
    model = _model(parameters)
    return _channels(model, torch.log(assets/model[0]))
