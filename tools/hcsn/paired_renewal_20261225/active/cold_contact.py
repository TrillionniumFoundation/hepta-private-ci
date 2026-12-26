"""Cold-start firing with C1 release and intact stopping-side price semantics."""

import math
import torch
from abandonment import inputs, contract, put_level, rate
from quotes import boundary, Q0, DQ
from stochastic_clock import MU, SIGMA, PERIOD, mix
from quote_inverse import invert_quotes


def net_drive(u, q):
    if not ((q >= Q0 - DQ) & (q <= Q0 + DQ)).all():
        raise ValueError("outside the calibrated contract band")
    x = inputs(u, q)
    e, p, _, b = contract(x, q, clip=True)
    return p / put_level(b)[0] - e / b


def onset(H, tau=0.25):
    """Use a cancellation-free polynomial at rest. Outside the band keep the old rate."""
    if tau <= 0 or tau > 1:
        raise ValueError("onset width")
    h = H.relu()
    t = (h / tau).clamp(max=1.0)
    p = h * t * (3.0 + t * (t - 3.0))
    return rate(p)


def mean(s):
    # The s=0 branch is used only after composition with the quartic onset.
    valid = s > 0
    r = torch.where(valid, s, 1.0).sqrt()
    w = MU * r / SIGMA
    v = torch.erf(w / math.sqrt(2.0))
    f = (
        MU * r.square() * (1 + v) / 2
        + SIGMA * r * torch.exp(-0.5 * w.square()) / math.sqrt(2 * math.pi)
        + SIGMA**2 / (2 * MU) * v
    )
    return torch.where(valid, f, 0.0)


K = float(mean(torch.tensor(1.0, dtype=torch.float64))) / PERIOD


def clock(H, tau=0.25, history=None):
    """History, if supplied, carries raw drives, so backward through chunks stays defined."""
    if (
        H.dtype != torch.float64
        or H.ndim == 0
        or not H.shape[-1]
        or not H.isfinite().all()
    ):
        raise ValueError("requires nonempty finite float64 drives")
    if history is None:
        history = H.new_zeros((*H.shape[:-1], 2))
    if (
        history.shape != (*H.shape[:-1], 2)
        or H.dtype != history.dtype
        or not history.isfinite().all()
    ):
        raise ValueError("history")
    raw = torch.cat([history, H], dim=-1)
    all_rates = onset(raw, tau)
    h = all_rates[..., 2:]
    prev = all_rates[..., 1:-1]
    old = all_rates[..., :-2]
    s = torch.stack((torch.zeros_like(h), prev, prev + old), -1)
    count = (mean(s + h[..., None]) - mean(s)).mean(-1) / PERIOD
    return torch.stack((h * (MU / PERIOD), count), -1), raw[..., -2:]


def encode(u, q, tau=0.25, history=None):
    dc, state = clock(net_drive(u, q), tau, history)
    return boundary(Q0 + DQ * (2 * mix(dc) / K - 1)), state


def read(price):
    t = invert_quotes(price)
    a, b = ((1 + t) * (K / 2)).unbind(-1)
    return torch.stack((1.5 * a - 0.5 * b, 1.5 * b - 0.5 * a), -1)
