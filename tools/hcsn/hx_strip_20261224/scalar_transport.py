"""Condition scalar observations before transfer. No affine weights needed at the encoder."""

from typing import NamedTuple
import torch
from all_layers import decode_contract, first_drive, write_layer
from hepta_flow import HeptaContinuousSpiking, BoundaryFlow
from minimal_layers import write_minimal, Minimal


class Coding(NamedTuple):
    fields: tuple[torch.Tensor, ...]
    scales: tuple[torch.Tensor, ...]
    rows: tuple[torch.Tensor, ...]
    transformed: bool

    def bytes(self):
        return sum(a.numel() * a.element_size() for a in self.fields + self.scales + self.rows)


def quantize(block):
    if not block.numel() or not block.isfinite().all():
        raise ValueError("invalid block")
    limit = block.abs().max()
    s = (limit / 32767 if limit > 0 else block.new_tensor(1.0)).float()
    if not s.isfinite() or s <= 0:
        raise ValueError("block outside FP32 scale range")
    return (block / s.double()).round().clamp(-32767, 32767).short(), s


@torch.no_grad()
def encode(packet, transformed=True, integer=True):
    if len(packet.rows) != len(packet.first) + 1:
        raise ValueError("expected indexed observations")
    pairs, first, scores, rows = packet.cast(torch.double)
    if transformed:
        curve = BoundaryFlow(dtype=torch.double)
        pairs = decode_contract(pairs)
        first = tuple(first_drive(curve, z, b) for z, b in zip(pairs, first, strict=True))
    values = (pairs, *first, scores)
    if integer:
        payload, scales = zip(*(quantize(v) for v in values))
    else:
        payload = tuple(v.half() for v in values)
        scales = ()
    return Coding(payload, scales, rows, transformed)


def unpack(c):
    if len(c.fields) < 3 or len(c.rows) != len(c.fields) - 1:
        raise ValueError("field count")
    if c.scales:
        if (
            len(c.scales) != len(c.fields)
            or any(
                s.dtype != torch.float32 or s.shape != () or not torch.isfinite(s) or s <= 0
                for s in c.scales
            )
            or any(q.dtype != torch.int16 for q in c.fields)
        ):
            raise ValueError("invalid int16 fields")
        fields = tuple(a.double() * s.double() for a, s in zip(c.fields, c.scales, strict=True))
    else:
        if any(a.dtype != torch.float16 for a in c.fields):
            raise ValueError("invalid FP16 fields")
        fields = tuple(a.double() for a in c.fields)
    if any(w.device.type != "cpu" or not w.numel() or not w.isfinite().all() for w in fields):
        raise ValueError("invalid values")
    return Minimal(fields[0], fields[1:-1], fields[-1], c.rows)


@torch.no_grad()
def decode(x, code):
    packet = unpack(code)
    if not code.transformed:
        return write_minimal(x, packet)
    z, drives, scores, rows = packet
    if (
        z.ndim != 3
        or z.size(2) != 2
        or scores.ndim != 2
        or x.ndim != 3
        or x.size(1) != 8
        or x.dtype != torch.double
        or not x.isfinite().all()
        or x.device.type != "cpu"
        or len(x) > 256
    ):
        raise ValueError("invalid probe or packet shape")
    depth, w, _ = z.shape
    if len(drives) != depth:
        raise ValueError("depth")
    with torch.random.fork_rng(devices=[]):
        net = HeptaContinuousSpiking(
            x.size(-1), scores.size(1), w, depth, dtype=torch.double
        ).eval()
    net.contract_logit.copy_(z)
    a = x[:, 0]
    stats = []
    for i, (m, b, ids) in enumerate(
        zip([*net.blocks, net.head], [*drives, scores], rows, strict=True)
    ):
        n = m.in_features + 1
        if (
            ids.dtype != torch.uint8
            or ids.device.type != "cpu"
            or ids.shape != (n,)
            or int(ids.max()) >= len(x)
            or ids.unique().numel() != n
            or b.shape != (n, m.out_features)
        ):
            raise ValueError("incompatible coordinates")
        features = net.encode(x[ids.long()]).flatten(1) if i == depth else a[ids.long()]
        stats.append(write_layer(m, features, b))
        if i < depth - 1:
            a = net.flow(m(a)[:, None], z[i]).message[:, 0]
    return net, stats
