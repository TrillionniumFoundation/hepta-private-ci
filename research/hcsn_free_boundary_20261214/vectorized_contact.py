"""FP64 finite-sum coefficient candidate; same degree16/32 research profiles."""
import math
import torch
from polynomial_contact import LOWER, UPPER, closed_model, KERNEL
from tensor_kernel import _cdf, _require, _tensor_contract


def powers(base, degree):
    return torch.cat((torch.ones_like(base)[..., None],
                      base[..., None].expand(*base.shape, degree)), -1).cumprod(-1)


def prepare(parameters, degree=32):
    if degree not in (16, 32):
        raise ValueError("only declared degree profiles")
    model = closed_model(parameters)
    boundary, _, recovery, _, a, z, h, s2, scale, p, w, d, delta, tax, coupon, maturity = model[:16]
    length = degree-1
    n = torch.arange(length, device=parameters.device)
    factorial = parameters.new_tensor([float(math.factorial(i)) for i in range(degree+1)])
    j = n[None, :]
    density_power = (n[:, None]-2*j).clamp_min(0)
    density = (powers(-a, length-1)[..., density_power]
               *powers(-.5/scale.square(), length-1)[..., None, :]
               /(factorial[density_power]*factorial[None, :length])
               *(2*j <= n[:, None])).sum(-1)
    zero = torch.zeros_like(a)
    exponent = torch.stack((zero, -2*a, -a+h, -a-h), -1)
    c = torch.stack((-a*scale, a*scale, -h*scale, h*scale), -1)
    initial_density = -torch.exp(-.5*c.square())/(scale[..., None]*math.sqrt(2*math.pi))
    exponent_powers = powers(exponent, length-1)
    convolution_power = (n[:, None]-1-j).clamp_min(0)
    convolution = (exponent_powers[..., convolution_power]
                   *density[..., None, None, :]
                   *factorial[None, :length]/factorial[:length, None]
                   *(j < n[:, None])).sum(-1)
    g = _cdf(c)[..., None]*exponent_powers/factorial[:length]+initial_density[..., None]*convolution
    weights = torch.stack((-d, -d, recovery/maturity-w, recovery/maturity-w), -1)
    bonds = (weights[..., None]*g).sum(-2)+(w+d)[..., None]*(n == 0)
    bonds = torch.where(n == 0, (recovery/maturity)[..., None], bonds)
    source_a = delta[..., None]*boundary[..., None]/factorial[:length]+bonds
    source_a = source_a-((1-tax)*coupon+p)[..., None]*(n == 0)
    source_m = -bonds+(coupon+p)[..., None]*(n == 0)
    output_n = torch.arange(degree+1, device=parameters.device)
    green_power = (output_n[:, None]-j-1).clamp_min(0)
    green_ratio = factorial[None, :length]/factorial[:, None]*(j <= output_n[:, None]-2)
    def forced(source, root):
        u, v = -a+root, -a-root
        green = ((powers(u, degree)[..., green_power]-powers(v, degree)[..., green_power])
                 /(u-v)[..., None, None]*green_ratio)
        return -2/s2[..., None]*(green*source[..., None, :]).sum(-1)
    equity = forced(source_a, z)
    u, v = -a+h, -a-h
    homogeneous = recovery[..., None]*((1-v)[..., None]*powers(u, degree)
                    +(u-1)[..., None]*powers(v, degree))/((u-v)[..., None]*factorial)
    debt = homogeneous+forced(source_m, h)
    debt = torch.where(output_n < 2, recovery[..., None], debt)
    return (*model, equity/boundary[..., None], debt, degree)


def channels(model, margin):
    _tensor_contract(margin)
    degree = model[-1]
    low, high = (-.08, .08) if degree == 16 else (-.1, .3)
    if not margin.numel():
        raise ValueError("empty margins")
    _require(torch.isfinite(margin) & (margin >= low) & (margin <= high), "vectorized margin profile")
    boundary, alpha, recovery, infinity = model[:4]
    positive = margin.clamp_min(0)
    xp = powers(positive, degree)
    call = (model[-3][..., 2:]*xp[..., :degree-1]).sum(-1)*positive.square()
    debt = (model[-2]*xp).sum(-1)
    debt = torch.where(margin <= 0, recovery*torch.exp(margin), debt)
    output = torch.stack(torch.broadcast_tensors(boundary, alpha, call, 1-debt/infinity), -1)
    _require(torch.isfinite(output), "nonfinite vectorized output")
    return output


def contact_values(coordinates, degree=32):
    if coordinates.ndim < 1 or coordinates.shape[-1] != 9:
        raise ValueError("expected [...,9] coordinates")
    return channels(prepare(coordinates[..., :8], degree), coordinates[..., 8])
