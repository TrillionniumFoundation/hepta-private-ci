"""A square system per layer. Each later design is recomputed from previously decoded layers."""

from typing import NamedTuple
import scipy.linalg
import torch

from all_layers import decode_contract, first_drive, write_layer
from hepta_flow import HeptaContinuousSpiking


class Minimal(NamedTuple):
    calibration: torch.Tensor
    first: tuple[torch.Tensor, ...]
    scores: torch.Tensor
    rows: tuple[torch.Tensor, ...]

    def cast(self, dtype):
        return Minimal(
            self.calibration.to(dtype),
            tuple(x.to(dtype) for x in self.first),
            self.scores.to(dtype),
            self.rows,
        )

    def sizes(self):
        values = (self.calibration, *self.first, self.scores)
        return sum(a.numel() * a.element_size() for a in values), sum(
            a.numel() * a.element_size() for a in self.rows
        )


def pivots(design):
    M = torch.cat((design, design.new_ones(len(design), 1)), 1)
    idx = scipy.linalg.qr(M.T.numpy(), mode="economic", pivoting=True)[2]
    return torch.as_tensor(idx[: M.shape[1]].copy(), dtype=torch.uint8)


@torch.no_grad()
def reduce_packet(obs, x, net, pivot):
    if len(x) > 256 or len(x) < max(x.size(-1), 8 * obs.first.size(-1)) + 1:
        raise ValueError("input pool size")
    columns = (
        [x.shape[-1] + 1]
        + [obs.first.shape[-1] + 1] * (len(net.blocks) - 1)
        + [net.head.in_features + 1]
    )
    rows = ()
    if pivot:
        hidden = net.flow.mix[0, 0] * (obs.first[:-1] - net.flow.center[0])
        rows = tuple(pivots(Z) for Z in [x[:, 0], *hidden, net.encode(x).flatten(1)])
    values = [
        a[rows[i].long()] if pivot else a[: columns[i]].clone()
        for i, a in enumerate([*obs.first, obs.scores])
    ]
    return Minimal(obs.calibration, tuple(values[:-1]), values[-1], rows)


@torch.no_grad()
def write_minimal(x, packet):
    if (
        x.ndim != 3
        or x.shape[1] != 8
        or not x.numel()
        or len(x) > 256
        or x.dtype != torch.double
        or x.device.type != "cpu"
        or not x.isfinite().all()
    ):
        raise ValueError("expected finite CPU probe pool")
    if any(
        a.device.type != "cpu"
        or a.dtype not in (torch.float16, torch.float32, torch.float64)
        or not a.isfinite().all()
        for a in [packet.calibration, *packet.first, packet.scores]
    ):
        raise ValueError("invalid measurements")
    pairs, first, scores, rows = packet.cast(torch.double)
    if (
        pairs.ndim != 3
        or pairs.size(2) != 2
        or not pairs.numel()
        or scores.ndim != 2
        or not scores.numel()
    ):
        raise ValueError("contract or score shape")
    depth, w, _ = pairs.shape
    if len(first) != depth or len(rows) not in (0, depth + 1):
        raise ValueError("inconsistent depth")

    def select(i, n):
        if n > len(x):
            raise ValueError("insufficient probes")
        if not rows:
            return torch.arange(n)
        idx = rows[i]
        if (
            idx.dtype != torch.uint8
            or idx.device.type != "cpu"
            or idx.shape != (n,)
            or idx.unique().numel() != n
            or int(idx.max()) >= len(x)
        ):
            raise ValueError("invalid row index")
        return idx.long()

    with torch.random.fork_rng(devices=[]):
        net = HeptaContinuousSpiking(
            x.size(-1), scores.shape[1], w, depth, dtype=torch.double
        ).eval()
    net.contract_logit.copy_(decode_contract(pairs))
    metrics = []
    a = x[:, 0]
    for i, layer in enumerate(net.blocks):
        idx = select(i, layer.in_features + 1)
        if first[i].shape != (len(idx), w):
            raise ValueError("first frame shape")
        d = first_drive(net.flow, net.contract_logit[i], first[i])
        metrics.append(write_layer(layer, a[idx], d))
        if i < depth - 1:
            a = net.flow(layer(a)[:, None], net.contract_logit[i]).message[:, 0]
    idx = select(depth, net.head.in_features + 1)
    if len(scores) != len(idx):
        raise ValueError("score count")
    metrics.append(write_layer(net.head, net.encode(x[idx]).flatten(1), scores))
    return net, metrics
