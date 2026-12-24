"""Write a calibrated HCSN from real-valued boundary targets and final scores."""

from functools import lru_cache
from typing import NamedTuple
import torch

from contracts import nominal, RANGES, coefficients
from hepta_flow import HeptaContinuousSpiking, split_channels


class Packet(NamedTuple):
    # axes are [depth,width,probe], [depth,examples,width], [examples,classes]
    calibration: torch.Tensor
    first: torch.Tensor
    scores: torch.Tensor

    def cast(self, dtype):
        return Packet(*(v.to(dtype) for v in self))

    def bytes(self):
        return sum(x.numel() * x.element_size() for x in self)


@torch.no_grad()
def observe(net, x):
    """Source-side measurement on the unmodified network and two reset experiments."""
    depth, w, _ = net.contract_logit.shape
    u = x.new_tensor([8, 43]) / 256
    probe = torch.atanh((u - 0.1) / 0.07)[:, None, None].expand(2, 1, w)
    readings = []
    for i in range(depth):
        readings.append(net.flow(probe, net.contract_logit[i]).boundary[:, 0].T)
    tr = net.stream(x)
    return Packet(
        torch.stack(readings),
        torch.stack([a.boundary[:, 0] for a in tr]),
        net.head(tr[-1].message.flatten(1)),
    )


@lru_cache(1)
def calibration():
    # The existing pair reader imports the generated reference module, even on its algebraic path.
    from identify import transform

    return transform()


def decode_contract(pairs):
    from identify import recover

    estimates, ok = recover(pairs.reshape(-1, 2).numpy(), calibration())
    if not ok.all():
        raise ValueError("infeasible contract readings")
    a, b = pairs.new_tensor(RANGES).T
    base = pairs.new_tensor(nominal())
    s = pairs.new_tensor(estimates)
    if not ((a < s) & (s < b)).all():
        raise ValueError("finite logits require interior contracts")
    return (((s - a) / (b - s)).log() - ((base - a) / (b - base)).log()).reshape_as(pairs)


def first_drive(flow, logit, obs):
    """Invert the increasing first-frame boundary, rejecting both saturation endpoints."""
    c = coefficients(logit)
    _, a0, p0 = split_channels(flow.rest, c)
    dist = torch.full_like(obs, 0.2)

    def boundary(u):
        s, a, h = split_channels(flow.sample(u, dist), c)
        return 0.08775 * torch.tanh(8 * (a - a0) + 6 * (1 - s + h - p0))

    lo = torch.full_like(obs, 0.03)
    hi = torch.full_like(obs, 0.17)
    if not ((obs > boundary(lo)) & (obs < boundary(hi))).all():
        raise ValueError("unreachable first boundary")
    for _ in range(53):
        mid = (lo + hi) * 0.5
        left = boundary(mid) < obs
        lo, hi = torch.where(left, mid, lo), torch.where(left, hi, mid)
    d = torch.atanh(((lo + hi) * 0.5 - 0.1) / 0.07)
    if not torch.isfinite(d).all():
        raise ValueError("insufficient precision for a finite drive")
    return d


@torch.no_grad()
def write_layer(layer, x, target):
    A = torch.cat([x, x.new_ones(len(x), 1)], 1)
    if A.shape[0] < A.shape[1]:
        raise ValueError("insufficient rows")
    fit = torch.linalg.lstsq(A, target, driver="gelsd")
    if int(fit.rank) != A.shape[1]:
        raise ValueError("rank deficient design")
    theta = fit.solution
    if not torch.isfinite(theta).all():
        raise ValueError("nonfinite solution")
    layer.weight.copy_(theta[:-1].T)
    layer.bias.copy_(theta[-1])
    return dict(
        columns=A.shape[1],
        condition=float(fit.singular_values[0] / fit.singular_values[-1]),
        residual=float((A @ theta - target).abs().max()),
    )


@torch.no_grad()
def write_network(x, packet):
    """CPU reference. No source weights or labels. Inputs to the ordinary probes are known."""
    if x.ndim != 3 or x.shape[1] != 8 or x.dtype != torch.double or x.device.type != "cpu":
        raise ValueError("expected eight frames on a CPU, double precision")
    if (
        not x.numel()
        or not torch.isfinite(x).all()
        or any(
            a.device.type != "cpu"
            or a.dtype not in (torch.float32, torch.float64)
            or not torch.isfinite(a).all()
            for a in packet
        )
    ):
        raise ValueError("invalid observations")
    pairs, first, scores = packet.cast(torch.double)
    if pairs.ndim != 3 or pairs.size(2) != 2 or not pairs.numel():
        raise ValueError("invalid calibration rows")
    depth, w, _ = pairs.shape
    if (
        first.shape != (depth, len(x), w)
        or scores.ndim != 2
        or scores.shape[0] != len(x)
        or scores.shape[1] < 1
    ):
        raise ValueError("inconsistent observations")
    if len(x) < max(8 * w, x.size(-1)) + 1:
        raise ValueError("insufficient rows")
    logits = decode_contract(pairs)
    with torch.random.fork_rng(devices=[]):
        net = HeptaContinuousSpiking(x.size(-1), scores.size(1), w, depth, dtype=torch.double)
    net.eval()
    net.contract_logit.copy_(logits)
    diagnostics = []
    a = x[:, 0]
    for i, block in enumerate(net.blocks):
        d = first_drive(net.flow, logits[i], first[i])
        diagnostics.append(write_layer(block, a, d))
        a = net.flow.mix[0, 0] * (first[i] - net.flow.center[0])
    diagnostics.append(write_layer(net.head, net.encode(x).flatten(1), scores))
    return net, diagnostics
