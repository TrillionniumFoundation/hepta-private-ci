"""A C1 signed log-distance coordinate, evaluated inside an analytic stopping solution."""

from functools import lru_cache
from math import log, sqrt, tanh
import torch
import restart_wire as w

LOG2 = log(2.0)
LEFT_LIMIT = -0.30


@lru_cache(None)
def constants():
    state, o, b, r0, L, rlo, rhi, *_ = w.constants()
    yc = sqrt(2 * w.WIDTH * rlo)
    h = (r0 - rlo) / L
    edge = w.WIDTH * (1 - b / 2)
    assert w.A0 + w.SPAN * tanh(LEFT_LIMIT) < edge < w.A0
    assert h > 0.49 and h < 0.5
    return float(b), float(r0), float(L), float(rlo), yc, float(h), float(edge)


def coordinate(d):
    """Exactly the boundary coordinate. No intermediate absolute price subtraction."""
    if d.dtype != torch.double:
        raise TypeError("reference uses double precision")
    b, m, L, rlo, y0, h, edge = constants()
    # log(1 +/- tanh(d)), including values beyond the resolution of 1 +/- tanh(d).
    zero = torch.zeros_like(d)
    positive = torch.logaddexp(zero, 2 * d) - LOG2
    logt = LOG2 - torch.logaddexp(zero, -2 * d)
    a = w.incentive(d)
    u = a.clamp(max=edge)
    y = 2 * u / (1 + torch.sqrt(1 - (2 * b / w.WIDTH) * u))
    pair = y + y0
    left = h * (logt + torch.log((w.SPAN / (m - rlo)) * pair / (2 * w.WIDTH - b * pair)))
    middle = h * torch.log1p(d.clamp_min(LEFT_LIMIT).tanh() / h)
    return torch.where(d >= 0, positive, torch.where(a >= edge, middle, left))


def from_boundary(y):
    """Only for previously representable prices. This operation cannot recover a lost bit."""
    h = constants()[5]
    z = w.normalize(y)
    if not bool(((z < 1) & (z > -h)).all()):
        raise ValueError("outside represented interval")
    a = torch.where(z >= 0, torch.ones_like(z), torch.full_like(z, -h))
    return -a * torch.log1p(-z / a)


def physical_z(q):
    h = constants()[5]
    # The sign-dependent constants preserve a unit derivative at zero.
    a = torch.where(q >= 0, torch.ones_like(q), torch.full_like(q, -h))
    return -a * torch.expm1(-q / a)


def recover(q):
    """Decode the total drive without subtracting a boundary from its limiting value."""
    if q.dtype != torch.double:
        raise TypeError("reference uses double precision")
    b, m, L, rlo, y0, h, edge = constants()
    z = physical_z(q)
    left = q.clamp_max(0.0) / h
    r = rlo + (m - rlo) * torch.exp(left)
    y = torch.sqrt((2 * w.WIDTH) * r)
    logt = left + torch.log(((m - rlo) / w.SPAN) * (2 * w.WIDTH / (y + y0) - b))
    dneg = 0.5 * (logt - torch.log(2 - torch.exp(logt)))
    dpos = 0.5 * (q + torch.log(2 - torch.exp(-q.clamp_min(0.0))))
    dmid = torch.atanh(z.clamp(-0.45, 0.45))
    return torch.where(q >= 0, dpos, torch.where(r >= 0.5 * w.WIDTH, dmid, dneg))


def transmit(x, mode=w.Regime()):
    if x.ndim < 2 or x.size(-2) == 0:
        raise ValueError("empty path")
    read = w.aligned(x[..., 0, :])
    delay = h = 0.0
    rows = []
    for u in x.unbind(-2):
        signal = coordinate(u + h)
        c, p = read(w.denormalize(physical_z(signal)))
        delay = mode.leak * delay + (1 - mode.leak) * c
        h = mode.gain * p - mode.recovery * delay
        rows.append(signal)
    return torch.stack(rows, -2)


def inverse(q, mode=w.Regime()):
    d = recover(q)
    price = w.denormalize(physical_z(q))
    source = w.aligned(q[..., 0, :])
    f = w.feedback(price, mode, source)
    return torch.cat((d[..., :1, :], d[..., 1:, :] - f[..., :-1, :]), -2)


def quantize(q, kind):
    if isinstance(kind, int) and kind > 0:
        code = torch.round(q * (32767.0 / kind))
        if not (q.abs() <= kind).all():
            raise ValueError("preset range exceeded")
        return code.to(torch.int16)
    if kind not in (torch.float16, torch.bfloat16, torch.float32):
        raise TypeError("unknown scheme")
    raw = q.to(kind)
    if not torch.isfinite(raw).all():
        raise ValueError("overflow")
    return raw


def decompress(code, kind):
    if isinstance(kind, int) and kind > 0:
        if code.dtype != torch.int16 or (code == -32768).any():
            raise ValueError("invalid signed code")
        return code.double() * (kind / 32767.0)
    if code.dtype != kind or not torch.isfinite(code).all():
        raise ValueError("invalid float")
    return code.double()
